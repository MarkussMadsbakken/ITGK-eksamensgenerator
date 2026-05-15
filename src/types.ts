import { z } from "zod";

export const examQuestionSchema = z.object({
    questionText: z.string(),
    maxPoints: z.number(),
    questionTitle: z
        .string()
        .describe("Question number and first few words, e.g. '3 some_func'"),
    solution: z
        .string()
        .describe(
            "A complete, correct Python implementation that solves the question as written. Must match the function signature, handle all specified edge cases and exceptions, and produce the exact outputs shown in the examples."
        ),
});

export type ExamQuestion = z.infer<typeof examQuestionSchema>;

export type KnowledgePoint = {
    vector: number[];
    text: string;
    metadata?: Record<string, any>;
};

// Exam generation events
type CritiqueStartEvent = {
    type: "critiqueStart";
};

type CritiqueEndEvent = {
    type: "critiqueEnd";
    passes: boolean;
};

type CodeValidEvent = {
    type: "codeValid";
    isValid: boolean;
};

/**
 * Events emitted during critique pass
 */
type CritiqueEvent = CritiqueStartEvent | CritiqueEndEvent | CodeValidEvent;

type TextGenerationEvent = {
    type: "textGeneration";
    text?: string;
};

type TextGenerationStartEvent = {
    type: "textGenerationStart";
};

type TextGenerationEndEvent = {
    type: "textGenerationEnd";
};

/**
 * Events emitted as a result of tet generation during exam generation
 */
type GenerationEvent =
    | TextGenerationEvent
    | TextGenerationStartEvent
    | TextGenerationEndEvent;

type SearchExamSourcesToolStartEvent = {
    toolName: "search_exam_sources";
    query: string;
};

type OtherToolStartEvent = {
    toolName: "other";
    query: string;
};

type ToolUseStartEvent = {
    type: "toolUseStart";
} & (SearchExamSourcesToolStartEvent | OtherToolStartEvent);

type SearchExamSourcesToolEndEvent = {
    toolName: "search_exam_sources";
    numResults: number;
    query: string;
};

type OtherToolEndEvent = {
    toolName: "other";
    resultSummary: string;
};

type ToolUseEndEvent = {
    type: "toolUseEnd";
} & (SearchExamSourcesToolEndEvent | OtherToolEndEvent);

/**
 * Events emitted as a consequence of tool usage during generation or critique
 */
type ToolUseEvent = ToolUseStartEvent | ToolUseEndEvent;

type ErrorEvent = {
    type: "error";
    errorMessage: string;
};

/**
 * Events emitted during the exam generation process
 */
export type ExamGenerationEvent =
    | GenerationEvent
    | CritiqueEvent
    | ToolUseEvent
    | ErrorEvent;

export type GenerationInfo = {
    knowledgeRetrieval: {
        query: string;
        numResults: number;
    }[];
    critiques: {
        examToReview: { questions: ExamQuestion[]; introduction: string };
        feedback: string;
        passes: boolean;
    }[];
    examsGenerated: number;
    tokens: {
        prompt: number;
        completion: number;
    };
    examGenerationTimeMs: number;
};

export type GenerateExamParams = {
    courseCode: string;
    model?: string;
    onGenerationEvent?: (event: ExamGenerationEvent) => void;
};

type GeneratedExam = {
    questions: ExamQuestion[];
    introduction: string;
    datastructure: string;
};

export type ExamGenerator = (params: GenerateExamParams) => Promise<{
    exam: GeneratedExam;
    generationInfo: GenerationInfo;
}>;

export type AnalysisResult = {
    configuration: {
        chainType: string;
        knowledgeBase: string;
        model: string;
    };
    examName: string;
    configName: string;
    dataPoints: AnalysisDataPoint[];
};

export type NoDisallowedConstructsDataPoint = {
    type: "noDisallowedConstructs";
    hasDisallowedConstructs: boolean;
    disallowedConstructs: {
        taskNumber: number;
        constructName: string;
        constructDetails?: string;
    }[];
};

export type FunctionProgressionDataPoint = {
    type: "functionProgression";
    hasProgression: boolean;
    progression: {
        taskNumber: number;
        callsToEarlierFunctions: {
            functionName: string;
            definedInTaskNumber: number;
            callCount: number;
        }[];
    }[];
};

export type PotentialFunctionProgressionDataPoint = {
    type: "potentialFunctionProgression";
    analysisModel: string;
    currentTaskNumber: number;
    hasPotentialProgression: boolean;
    timesVerified: number;
    timesFailed: number;
    potentialProgression: {
        taskNumber: number;
        callsToEarlierFunctions: string[];
    }[];
};

export type FunctionParameterCountDataPoint = {
    type: "functionParameterCount";
    passed: boolean;
    averageParamCount: number;
    allParamCounts: number[];
    violations: {
        taskNumber: number;
        functionName: string;
        paramCount: number;
        lineno: number;
    }[];
};

export type AstParseFailureDataPoint = {
    type: "astParseFailure";
    taskNumber: number;
    errorMessage: string;
};

export type ThemeAnalysisDataPoint = {
    type: "themeAnalysis";
    theme: string;
    themeKeywords: string[];
};

export type DifficultyRankingDataPoint = {
    type: "difficultyRanking";
    questionRankings: {
        questionTitle: string;
        rank: number;
        rationale?: string;
    }[];
    followsExpectedProgression: {
        swapsNeeded: number;
        followsProgression: boolean;
    };
};

export type ReferenceSolutionValidityDataPoint = {
    type: "referenceSolutionValidity";
    analysisModel: string;
    taskNumber: number;
    isValid: boolean;
    timesVerified: number;
    timesFailed: number;
    issues?: string[];
};

export type NumberOfTasksDataPoint = {
    type: "numberOfTasks";
    numTasks: number;
};

export type GenerationInfoDataPoint = {
    type: "generationInfo";
    promptTokens: number;
    completionTokens: number;
    generationTimeMs: number;
    examsGenerated: number;
    critiqueRounds: number;
    critiquePasses: number;
};

export type AnalysisDataPoint =
    | NoDisallowedConstructsDataPoint
    | FunctionProgressionDataPoint
    | PotentialFunctionProgressionDataPoint
    | FunctionParameterCountDataPoint
    | AstParseFailureDataPoint
    | ThemeAnalysisDataPoint
    | DifficultyRankingDataPoint
    | ReferenceSolutionValidityDataPoint
    | NumberOfTasksDataPoint
    | GenerationInfoDataPoint;

export type AnalysisFunction = (params: {
    examFile: string;
    infoFile: string;
    referenceSolutions: string[];
}) => Promise<AnalysisDataPoint[]>;
