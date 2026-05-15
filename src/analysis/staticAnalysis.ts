import type { AnalysisDataPoint, AnalysisFunction } from "@/types";
import { spawnSync } from "node:child_process";

type DisallowedConstruct = { type: string; lineno?: number; details?: string };

export const staticExamAnalysis: AnalysisFunction = async ({
    referenceSolutions,
}) => {
    const dataPoints: AnalysisDataPoint[] = [];

    for (let i = 0; i < referenceSolutions.length; i++) {
        const referenceSolution = referenceSolutions[i];

        const isAstValid = testReferenceSolutionAstValidity(
            referenceSolution,
            i + 1
        );

        if (!isAstValid) {
            dataPoints.push({
                type: "astParseFailure",
                taskNumber: i + 1,
                errorMessage:
                    "Reference solution could not be parsed into AST.",
            });
            continue;
        }

        const disallowedConstructs =
            testReferenceSolutionContainsDisallowedConstructs(
                referenceSolution
            );

        dataPoints.push({
            type: "noDisallowedConstructs",
            hasDisallowedConstructs: disallowedConstructs.length > 0,
            disallowedConstructs: disallowedConstructs.map((construct) => ({
                taskNumber: i + 1,
                constructName: construct.type,
                constructDetails: construct.details,
            })),
        });
    }

    const parameterNumberResult =
        testReferenceSolutionParameterNumber(referenceSolutions);

    dataPoints.push({
        type: "functionParameterCount",
        passed: parameterNumberResult.passed,
        averageParamCount: parameterNumberResult.averageParamCount,
        allParamCounts: parameterNumberResult.allParamCounts,
        violations: parameterNumberResult.violations.map((violation) => ({
            taskNumber: violation.taskNumber,
            functionName: violation.functionName,
            paramCount: violation.paramCount,
            lineno: violation.lineno,
        })),
    });

    // Add number of tasks as a data point
    dataPoints.push({
        type: "numberOfTasks",
        numTasks: referenceSolutions.length,
    });

    return dataPoints;
};

function testReferenceSolutionAstValidity(
    referenceSolution: string,
    taskNumber: number
) {
    const currentDir = process.cwd();
    const scriptPath = `${currentDir}/src/analysis/ast_validity_check.py`;
    const result = spawnSync("python3", [scriptPath], {
        input: referenceSolution,
        encoding: "utf-8",
    });

    if (result.error || result.status !== 0) {
        return false;
    }

    return true;
}

/**
 * Checks if the reference solution does not contain disallowed constructs
 */
function testReferenceSolutionContainsDisallowedConstructs(
    referenceSolution: string
): DisallowedConstruct[] {
    const currentDir = process.cwd();
    const scriptPath = `${currentDir}/src/analysis/ast_constructs_check.py`;
    const result = spawnSync("python3", [scriptPath], {
        input: referenceSolution,
        encoding: "utf-8",
    });

    if (result.error || result.status !== 0) {
        throw new Error(`AST check failed: ${result.stderr}`);
    }

    return JSON.parse(result.stdout)
        .disallowed_constructs as DisallowedConstruct[];
}

type ParameterNumberResult = {
    taskNumber: number;
    functionName: string;
    paramCount: number;
    lineno: number;
};

type TestReferenceSolutionParameterNumberResult = {
    violations: ParameterNumberResult[];
    passed: boolean;
    averageParamCount: number;
    allParamCounts: number[];
};

function testReferenceSolutionParameterNumber(
    referenceSolutions: string[]
): TestReferenceSolutionParameterNumberResult {
    const currentDir = process.cwd();
    const scriptPath = `${currentDir}/src/analysis/ast_parameter_check.py`;
    const result = spawnSync("python3", [scriptPath], {
        input: JSON.stringify({ tasks: referenceSolutions }),
        encoding: "utf-8",
    });

    if (result.error || result.status !== 0) {
        throw new Error(`AST check failed: ${result.stderr}`);
    }

    return JSON.parse(
        result.stdout
    ) as TestReferenceSolutionParameterNumberResult;
}
