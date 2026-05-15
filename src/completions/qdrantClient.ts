import { QdrantClient } from "@qdrant/js-client-rest";

const client = new QdrantClient({
    host: process.env.QDRANT_HOST || "localhost",
    port: Number.parseInt(process.env.QDRANT_PORT || "6333"),
});

export default client;
