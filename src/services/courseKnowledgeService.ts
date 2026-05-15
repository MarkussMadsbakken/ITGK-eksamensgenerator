import {
    addCourseKnowledge,
    searchCourseKnowledge,
} from "./courseKnowledgeRepositoryService";
import { embedSearchQuery, embedToKnowledgePoint } from "./embeddingService";

type AddToKnowledgeParams = {
    courseCode: string;
    content: string | File;
};

/**
 * Adds a string or document to the knowledge base of a course.
 * @param params The content to add and the course code
 */
export async function addToKnowledge({
    courseCode,
    content,
}: AddToKnowledgeParams) {
    const knowledgePoints = await embedToKnowledgePoint({ content });
    return await addCourseKnowledge({ courseCode, points: knowledgePoints });
}

type SearchKnowledgeParams = {
    courseCode: string;
    query: string;
    topK?: number;
};

/**
 * Searches the knowledge base of a course with a query string.
 * @param params The query and the course code
 * @returns The search results from the knowledge base, sorted by relevance
 */
export async function searchKnowledge({
    courseCode,
    query,
    topK,
}: SearchKnowledgeParams) {
    const queryVector = await embedSearchQuery(query);

    return await searchCourseKnowledge({
        courseCode,
        queryVector,
        topK,
    });
}
