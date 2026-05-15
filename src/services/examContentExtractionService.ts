import model from "@/completions/idunClient";
import { createAgent } from "langchain";
import z from "zod";

const structureSchema = z.object({
    infoHeader: z.object({
        startAnchor: z
            .string()
            .describe(
                "First few unique words from the very start of the header"
            ),
        endAnchor: z
            .string()
            .describe(
                "First few unique words that mark the end of the header / start of first question"
            ),
    }),
    questions: z.array(
        z.object({
            title: z
                .string()
                .describe(
                    "Question number and first few words, e.g. '3 some_func'"
                ),
            startAnchor: z
                .string()
                .describe(
                    "Exact verbatim text from the start of this question"
                ),
            endAnchor: z
                .string()
                .describe(
                    "Exact verbatim text from the start of the NEXT question, or 'END_OF_EXAM' if last"
                ),
        })
    ),
});

type ExtractionResult = {
    infoHeader: {
        startAnchor: string;
        endAnchor: string;
        text: string;
    };
    questions: {
        title: string;
        startAnchor: string;
        endAnchor: string;
        text: string;
    }[];
};

function sliceByAnchor(
    fullText: string,
    startAnchor: string,
    endAnchor: string
): string {
    const startIndex = fullText.indexOf(startAnchor);
    if (startIndex === -1) {
        throw new Error(`Start anchor not found in text: "${startAnchor}"`);
    }

    if (endAnchor === "END_OF_EXAM") {
        return fullText.slice(startIndex).trim();
    }

    const endIndex = fullText.indexOf(endAnchor);
    if (endIndex === -1) {
        throw new Error(`End anchor not found in text: "${endAnchor}"`);
    }

    return fullText.slice(startIndex, endIndex).trim();
}

export async function extractInfoFromExam(
    examText: string
): Promise<ExtractionResult> {
    const splitterAgent = createAgent({
        model,
        tools: [],
        systemPrompt: `You are an assistant for extracting structured information from exams.
            You will be given the full text of an exam. Your job is to identify how to split it into sections.
            
            Sections:
            - An info header containing exam metadata (date, course code, instructions). No questions.
            - One section per question/sub-question.

            For each section, return:
            - startAnchor: a short verbatim string copied exactly from the beginning of that section
            - endAnchor: a short verbatim string copied exactly from the beginning of the NEXT section
              (or the string "END_OF_EXAM" for the last question)

            IMPORTANT: The anchor strings must be copied character-for-character from the text.
            Do not paraphrase or summarize them. They will be used for exact string matching.
            The anchor strings should ideally be at least 5-10 words long and include unique phrases to ensure they can be reliably found in the text.
            `,
        responseFormat: structureSchema,
    });

    const res = await splitterAgent.invoke({
        messages: [{ role: "user", content: examText }],
    });

    const structured = res.structuredResponse;

    // Slice actual text using anchors
    const result: ExtractionResult = {
        infoHeader: {
            ...structured.infoHeader,
            text: sliceByAnchor(
                examText,
                structured.infoHeader.startAnchor,
                structured.infoHeader.endAnchor
            ),
        },
        questions: structured.questions.map((q) => ({
            ...q,
            text: sliceByAnchor(examText, q.startAnchor, q.endAnchor),
        })),
    };

    return result;
}

const questionInfoSchema = z.object({
    questionType: z.string().describe("e.g. 'code writing', 'multiple choice'"),
    topics: z
        .array(z.string())
        .describe("List of topics covered by this question"),
    points: z.number().describe("Maximum points for this question"),
    title: z.string().describe("Short title for the question"),
});

export async function extractQuestionInfo(questionText: string) {
    const questionAgent = createAgent({
        model: model,
        tools: [],
        systemPrompt: `You are an assistant for extracting structured information from exam questions.
            You will be given the full text of a single exam question. Your job is to extract key information about the question.

            Return the following information:
            - questionType: A short description of the type of question (e.g. "code writing", "multiple choice", "essay")
            - topics: A list of topics that this question covers (e.g. ["recursion", "dynamic programming"])
            - points: The maximum number of points this question is worth
            - title: A short title for this question, ideally including the question number (e.g. "3a some_func")

            Only return the information in the specified format. Do not include any explanations or extra text.
        `,
        responseFormat: questionInfoSchema,
    });

    const res = await questionAgent.invoke({
        messages: [{ role: "user", content: questionText }],
    });

    return res.structuredResponse;
}

const headerInfoSchema = z.object({
    date: z.string().describe("The date of the exam"),
    courseCode: z.string().describe("The course code, e.g. 'TDT4100'"),
    examType: z.string().describe("The type of exam, e.g. 'final', 'midterm'"),
    title: z.string().describe("The title of the exam, if any"),
});

export async function extractHeaderInfo(headerText: string) {
    const headerAgent = createAgent({
        model: model,
        tools: [],
        systemPrompt: `You are an assistant for extracting structured information from the header of an exam.
            You will be given the full text of the header section of an exam.
            You should only extract the following information:
            - date: The date of the exam
            - courseCode: The course code, e.g. "TDT4100"
            - examType: The type of exam, e.g. "final", "midterm"
            - title: The title of the exam, if any

            Only return the information in the specified format. Do not include any explanations or extra text.
        `,
        responseFormat: headerInfoSchema,
    });

    const res = await headerAgent.invoke({
        messages: [{ role: "user", content: headerText }],
    });

    return res.structuredResponse;
}
