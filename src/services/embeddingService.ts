import embeddingsClient from "@/completions/embeddingClient";
import type { KnowledgePoint } from "@/types";
import { RecursiveCharacterTextSplitter } from "@langchain/textsplitters";
import { PDFLoader } from "@langchain/community/document_loaders/fs/pdf";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { splitExamIntoChunks } from "./examSplitterService";

const splitter = new RecursiveCharacterTextSplitter();

/**
 * Embeds some amount of chunks into knowledge points.
 * @param chunks The chunks to embed
 * @param type The type of the knowledge point
 * @returns A number of knowledge points
 */
async function embedChunks(
    chunks: string[],
    type: string
): Promise<KnowledgePoint[]> {
    const vectors = await embeddingsClient.embedDocuments(
        chunks.map((chunk) => `passage: ${chunk}`)
    );
    return chunks.map((chunk, i) => ({
        vector: vectors[i],
        text: chunk,
        type,
    }));
}

async function embedStringToKnowledgePoint(
    content: string
): Promise<KnowledgePoint[]> {
    const chunks = await splitter.splitText(content);
    const knowledgePoints = await embedChunks(chunks, "text");
    return knowledgePoints;
}

async function embedPdfToKnowledgePoint(file: File): Promise<KnowledgePoint[]> {
    const loader = new PDFLoader(file, {
        splitPages: false,
    });
    const docs = await loader.load();
    const chunks = await splitExamIntoChunks(
        docs.map((doc) => doc.pageContent).join("\n")
    );
    const outputDirectory = join(process.cwd(), "extracted-exams");
    await mkdir(outputDirectory, { recursive: true });

    const timestamp = new Date().toISOString().replaceAll(/[.:]/g, "-");
    const outputFilePath = join(
        outputDirectory,
        `exam-chunks-${timestamp}.json`
    );

    await writeFile(
        outputFilePath,
        JSON.stringify(
            {
                createdAt: new Date().toISOString(),
                sourceFileName: file.name,
                chunkCount: chunks.length,
                chunks,
            },
            null,
            2
        ),
        "utf-8"
    );

    const knowledgePoints = await embedChunks(chunks, "pdf");
    return knowledgePoints;
}

type EmbedToKnowledgePointParams = {
    content: string | File;
};

/**
 * Embeds some content to knowledge points.
 * @param params The content to embed
 * @returns A number of knowledge points
 */
export async function embedToKnowledgePoint({
    content,
}: EmbedToKnowledgePointParams): Promise<KnowledgePoint[]> {
    if (typeof content === "string") {
        return await embedStringToKnowledgePoint(content);
    }

    if (content.type === "application/pdf") {
        return await embedPdfToKnowledgePoint(content);
    }

    throw new Error("File embedding not implemented yet");
}

/**
 * Embeds a search query to a vector.
 * @param query The query to embed
 * @returns The embedded query as a vector
 */
export async function embedSearchQuery(query: string): Promise<number[]> {
    return embeddingsClient.embedQuery(`query: ${query}`);
}
