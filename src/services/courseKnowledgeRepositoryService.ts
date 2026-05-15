import qdrantClient from "@/completions/qdrantClient";
import type { KnowledgePoint } from "@/types";
import { v4 as uuidv4 } from "uuid";

export const ALIAS_NAME = "knowledge_base"; // your app always uses this
const COLLECTION_NAME = (version: string) => `knowledge_base_${version}`;

const VECTOR_SIZE = 4096;

export const getCurrentVersion = async (): Promise<string | null> => {
    const response = await qdrantClient.getAliases();
    const match = response.aliases.find((a) => a.alias_name === ALIAS_NAME);
    return match?.collection_name ?? null;
};

export const recreateKnowledgeBase = async (version: string) => {
    const collectionName = COLLECTION_NAME(version);

    await qdrantClient.recreateCollection(collectionName, {
        vectors: {
            size: VECTOR_SIZE,
            distance: "Cosine",
        },
    });

    await qdrantClient.updateCollectionAliases({
        actions: [
            {
                create_alias: {
                    collection_name: collectionName,
                    alias_name: ALIAS_NAME,
                },
            },
        ],
    });

    const previous = await getCurrentVersion();
    if (previous && previous !== collectionName) {
        await qdrantClient.deleteCollection(previous);
    }
};

type AddKnowledgeParams = {
    courseCode: string;
    points: KnowledgePoint[];
};

export async function addCourseKnowledge(params: AddKnowledgeParams) {
    const { courseCode, points } = params;

    await qdrantClient.upsert(ALIAS_NAME, {
        // upsert via alias
        points: points.map((point) => ({
            id: uuidv4(),
            vector: point.vector,
            payload: {
                courseCode,
                text: point.text,
            },
        })),
    });
}

type SearchKnowledgeParams = {
    courseCode: string;
    queryVector: number[];
    topK?: number;
};

export async function searchCourseKnowledge(params: SearchKnowledgeParams) {
    const { courseCode, queryVector, topK = 5 } = params;

    return qdrantClient.search(ALIAS_NAME, {
        vector: queryVector,
        limit: topK,
        filter: {
            must: [{ key: "courseCode", match: { value: courseCode } }],
        },
    });
}
