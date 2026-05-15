import { OpenAIEmbeddings } from "@langchain/openai";

const embeddingsClient = new OpenAIEmbeddings({
    apiKey: process.env.IDUN_API_KEY,
    configuration: {
        baseURL: process.env.IDUN_BASE_URL,
    },
    model: "Qwen/Qwen3-Embedding-8B",
});

export default embeddingsClient;
