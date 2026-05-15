import { ChatOpenAI } from "@langchain/openai";

export const model = new ChatOpenAI({
    //model: "openai/gpt-oss-120b",
    model: "moonshotai/Kimi-K2.5",
    apiKey: process.env.IDUN_API_KEY,
    configuration: {
        baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
    },
});

export const createModel = (modelName?: string) => {
    return new ChatOpenAI({
        model: modelName ?? "openai/gpt-oss-120b",
        apiKey: process.env.IDUN_API_KEY,
        streaming: true,
        configuration: {
            baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
        },
    });
};

export const creativeModel = new ChatOpenAI({
    model: "openai/gpt-oss-120b",
    apiKey: process.env.IDUN_API_KEY,
    temperature: 1.3,
    configuration: {
        baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
    },
});

export const createCreativeModel = (modelName?: string) => {
    return new ChatOpenAI({
        model: modelName ?? "openai/gpt-oss-120b",
        apiKey: process.env.IDUN_API_KEY,
        temperature: 1.3,
        configuration: {
            baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
        },
    });
};

export const strictModel = new ChatOpenAI({
    model: "openai/gpt-oss-120b",
    apiKey: process.env.IDUN_API_KEY,
    temperature: 0.2,
    configuration: {
        baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
    },
});

export const createStrictModel = (modelName?: string) => {
    return new ChatOpenAI({
        model: modelName ?? "openai/gpt-oss-120b",
        apiKey: process.env.IDUN_API_KEY,
        temperature: 0.2,
        configuration: {
            baseURL: process.env.IDUN_BASE_URL ?? "https://llm.hpc.ntnu.no/",
        },
    });
};

export default model;
