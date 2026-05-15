import {
  extractHeaderInfo,
  extractInfoFromExam,
  extractQuestionInfo,
} from "./examContentExtractionService";
import { writeFile, mkdir } from "node:fs/promises";
import path from "node:path";

export async function splitExamIntoChunks(exam: string): Promise<string[]> {
  const meta = await extractInfoFromExam(exam);
  console.log("Extracted exam");

  // Save the extracted meta to disk for seeding
  try {
    const outDir = path.join(process.cwd(), "extracted-exams");
    await mkdir(outDir, { recursive: true });
    const fileName = `exam-extraction-${new Date()
      .toISOString()
      .replaceAll(":", "-")
      .replaceAll(".", "-")}.json`;
    const outPath = path.join(outDir, fileName);
    await writeFile(outPath, JSON.stringify(meta, null, 2), "utf8");
    console.log("Wrote extracted meta to", outPath);
  } catch (err) {
    console.warn("Failed to write extracted meta:", err);
  }

  // extract the question info and header info in parallel
  const questionInfo = await Promise.all(
    meta.questions.map((q) => extractQuestionInfo(q.text)),
  );
  const headerInfo = await extractHeaderInfo(meta.infoHeader.text);
  const chunkHeader = `Course code: ${headerInfo.courseCode}\nDate: ${headerInfo.date}\nExam type: ${headerInfo.examType}\nTitle: ${headerInfo.title}\n\n`;

  const chunks = [`${chunkHeader} ${meta.infoHeader.text}`];

  meta.questions.forEach((q, i) => {
    const info = questionInfo[i];
    const chunk = [
      chunkHeader,
      `Question: ${i + 1} | Title: ${info.title}`,
      `Type: ${info.questionType} | Points: ${info.points}`,
      `Topics: ${info.topics.join(", ")}`,
      ``,
      q.text,
    ].join("\n");
    chunks.push(chunk);
  });

  return chunks;
}
