import { readFile, readdir } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import embeddingsClient from "../src/completions/embeddingClient";
import {
    addCourseKnowledge,
    getCurrentVersion,
    recreateKnowledgeBase,
} from "../src/services/courseKnowledgeRepositoryService";
import { RecursiveCharacterTextSplitter } from "@langchain/textsplitters";

const textSplitter = new RecursiveCharacterTextSplitter();

type ChunkSeedFile = {
    createdAt: string;
    sourceFileName: string;
    chunkCount: number;
    chunks: string[];
};

const EXAMS_DIRECTORY = join(process.cwd(), "qdrant", "seed-data", "exams");
const CURRICULUM_DIRECTORY = join(
    process.cwd(),
    "qdrant",
    "seed-data",
    "curriculum"
);

const isOnCorrectVersion = async (version: string) => {
    const current = await getCurrentVersion();
    return current === `knowledge_base_${version}`;
};

export async function seedCourseKnowledge() {
    const version = "all-knowledge";

    if (await isOnCorrectVersion(version)) {
        return;
    }

    await recreateKnowledgeBase(version);
    await seedExams();
    await seedCurriculum();
}

export async function seedExamsOnly() {
    const version = "exams-knowledge";
    if (await isOnCorrectVersion(version)) {
        return;
    }

    await recreateKnowledgeBase(version);
    await seedExams();
}

export async function seedNothing() {
    const version = "no-knowledge";
    if (await isOnCorrectVersion(version)) {
        return;
    }

    await recreateKnowledgeBase(version);
}

export async function seedCurriculum() {
    const files = (await readdir(CURRICULUM_DIRECTORY))
        .filter((fileName) => fileName.endsWith(".ipynb"))
        .sort((left, right) => left.localeCompare(right));

    if (files.length === 0) {
        console.log(`No curriculum files found in ${CURRICULUM_DIRECTORY}`);
        return;
    }

    for (const fileName of files) {
        const filePath = join(CURRICULUM_DIRECTORY, fileName);
        const fileContent = await readFile(filePath, "utf-8");
        const parsed = JSON.parse(fileContent);

        if (!parsed.cells || !Array.isArray(parsed.cells)) {
            console.log(`Skipping ${fileName}: no cells found`);
            continue;
        }

        // magic course code
        const courseCode = "TDT4109";

        // get relevant cells
        const fullTextFile = parsed.cells
            .filter(
                (cell: any) =>
                    cell.cell_type === "markdown" || cell.cell_type === "code"
            )
            .map((cell: any) => cell.source.join("")) as string[];

        // chunk the file
        const chunks = await textSplitter.splitText(fullTextFile.join("\n"));

        // add metadata to chunks
        const enrichedChunks = chunks.map(
            (chunk) =>
                `Course code: ${courseCode}\nType: curriculum\ntitle: ${fileName}\n\n${chunk}`
        );

        const vectors = await embeddingsClient.embedDocuments(
            enrichedChunks.map((chunk) => `passage: ${chunk}`)
        );

        await addCourseKnowledge({
            courseCode,
            points: enrichedChunks.map((text, index) => ({
                text,
                vector: vectors[index],
            })),
        });

        console.log(`Seeded ${enrichedChunks.length} chunks from ${fileName}`);
    }
}

function inferCourseCode(chunks: string[]): string {
    const courseCodeRegex = /Course code:\s*(\S+)/i;

    for (const chunk of chunks) {
        const match = courseCodeRegex.exec(chunk);
        if (match?.[1]) {
            return match[1].toUpperCase();
        }
    }

    return "UNKNOWN";
}

async function seedExams() {
    const files = (await readdir(EXAMS_DIRECTORY))
        .filter((fileName) => fileName.endsWith(".json"))
        .sort((left, right) => left.localeCompare(right));

    if (files.length === 0) {
        console.log(`No chunk files found in ${EXAMS_DIRECTORY}`);
        return;
    }

    for (const fileName of files) {
        const filePath = join(EXAMS_DIRECTORY, fileName);
        const fileContent = await readFile(filePath, "utf-8");
        const parsed = JSON.parse(fileContent) as ChunkSeedFile;

        if (!Array.isArray(parsed.chunks) || parsed.chunks.length === 0) {
            console.log(`Skipping ${fileName}: no chunks found`);
            continue;
        }

        const vectors = await embeddingsClient.embedDocuments(
            parsed.chunks.map((chunk) => `passage: ${chunk}`)
        );

        await addCourseKnowledge({
            courseCode: inferCourseCode(parsed.chunks),
            points: parsed.chunks.map((text, index) => ({
                text,
                vector: vectors[index],
            })),
        });

        console.log(`Seeded ${parsed.chunks.length} chunks from ${fileName}`);
    }

    console.log(`Seeded ${files.length} files from ${EXAMS_DIRECTORY}`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
    try {
        await seedCourseKnowledge();
    } catch (error) {
        console.error("Failed to seed Qdrant knowledge base:", error);
        process.exit(1);
    }
}
