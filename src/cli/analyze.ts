import { difficultyExamAnalysis } from "@/analysis/difficultyAnalysis";
import { functionProgressionAnalysis } from "@/analysis/functionProgression";
import { generationInfoAnalysis } from "@/analysis/generationInfoAnalysis";
import { referenceSolutionValidityAnalysis } from "@/analysis/referenceSolutionValidityAnalysis";
import { staticExamAnalysis } from "@/analysis/staticAnalysis";
import { themeExamAnalysis } from "@/analysis/themeAnalysis";
import type { AnalysisResult } from "@/types";
import chalk from "chalk";
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import prompts from "prompts";

/*
Sjekke om fasit kan kjøre
Sjekke om fasit kan inneholde for vanskelig kode (lambda, list comprehension, eksterne biblioteker)
Funksjoner har ikke for mange parametere
Ranger vanskelighetsnivået til oppgavene (med ai?)
Senere oppgaver inneholder funksjonskall fra tidligere oppgaver
Minimum 4 pensumemner (finne dette, kjøre automatisk kodescan
- Ekstrahere hva slags pensumemner som er brukt
Minst en nøstet struktur
*/

type AnalysisMode =
    | "static"
    | "theme"
    | "difficulty"
    | "solution-validity"
    | "function-progression"
    | "generation-info";

export async function analyzeExams(mode: AnalysisMode) {
    // get params and files
    const paramSet = await selectExamParams();

    for (const [chainType, knowledgeBase, model] of paramSet) {
        const files = getFilesFromArgs(chainType, knowledgeBase, model);
        console.log(
            chalk.green(`Found ${files.length} exam generations to analyze.`)
        );

        // get reference solutions
        const examsWithReferenceSolutions = files.map(
            ({ examFile, infoFile, examFilename, infoFilename }) => {
                const referenceSolutions =
                    extractReferenceSolutionFromFile(examFile);

                return {
                    examFile,
                    infoFile,
                    referenceSolutions,
                    examFilename,
                    infoFilename,
                };
            }
        );

        const results: AnalysisResult[] = [];

        for (const inputs of examsWithReferenceSolutions) {
            const analysisResult: AnalysisResult = {
                configuration: {
                    chainType,
                    knowledgeBase,
                    model,
                },
                examName: inputs.examFilename,
                configName: inputs.infoFilename,
                dataPoints: [],
            };

            console.log(
                chalk.blue(`Analyzing ${inputs.examFile} with mode ${mode}...`)
            );

            switch (mode) {
                case "static":
                    analysisResult.dataPoints.push(
                        ...(await staticExamAnalysis(inputs))
                    );
                    break;
                case "theme":
                    analysisResult.dataPoints.push(
                        ...(await themeExamAnalysis(inputs))
                    );
                    break;
                case "difficulty":
                    analysisResult.dataPoints.push(
                        ...(await difficultyExamAnalysis(inputs))
                    );
                    break;
                case "solution-validity":
                    analysisResult.dataPoints.push(
                        ...(await referenceSolutionValidityAnalysis(inputs))
                    );
                    break;
                case "function-progression":
                    analysisResult.dataPoints.push(
                        ...(await functionProgressionAnalysis(inputs))
                    );
                    break;
                case "generation-info":
                    analysisResult.dataPoints.push(
                        ...(await generationInfoAnalysis(inputs))
                    );
                    break;
            }

            // push the finished analysis result
            results.push(analysisResult);
        }
        console.log(chalk.green("Analysis complete."));

        // save results to file
        const outputPath = `analysis-results/${chainType}-${knowledgeBase}-${model}-${mode}-analysis.json`;
        try {
            mkdirSync("analysis-results", { recursive: true });
            await import("node:fs/promises").then((fs) =>
                fs.writeFile(
                    outputPath,
                    JSON.stringify(results, null, 2),
                    "utf-8"
                )
            );
            console.log(chalk.green(`Analysis results saved to ${outputPath}`));
        } catch (error) {
            console.error(
                chalk.red(
                    `Failed to save analysis results: ${(error as Error).message}`
                )
            );
        }
    }
}

async function selectExamParams() {
    const response = await prompts({
        type: "multiselect",
        name: "options",
        message: "What combinations do you want to analyze?",
        choices: [
            {
                title: "Naive generation, all knowledge, openai",
                value: ["naive", "all-knowledge", "openai"],
            },
            {
                title: "Single agent generation, all knowledge, openai",
                value: ["single-agent", "all-knowledge", "openai"],
            },
            {
                title: "Multi-agent generation, all knowledge, openai",
                value: ["multi-agent", "all-knowledge", "openai"],
            },
            {
                title: "Naive generation, all knowledge, moonshotai",
                value: ["naive", "all-knowledge", "moonshotai"],
            },
            {
                title: "Single agent generation, all knowledge, moonshotai",
                value: ["single-agent", "all-knowledge", "moonshotai"],
            },
            {
                title: "Multi-agent generation, all knowledge, moonshotai",
                value: ["multi-agent", "all-knowledge", "moonshotai"],
            },
            {
                title: "Naive generation, all knowledge, mistralai",
                value: ["naive", "all-knowledge", "mistralai"],
            },
            {
                title: "Single agent generation, all knowledge, mistralai",
                value: ["single-agent", "all-knowledge", "mistralai"],
            },
            {
                title: "Multi-agent generation, all knowledge, mistralai",
                value: ["multi-agent", "all-knowledge", "mistralai"],
            },
        ],
        min: 1, // optional: enforce at least one selection
    });

    if (!response.options || response.options.length === 0) {
        throw new Error("No options selected");
    }

    return response.options as [string, string, string][];
}

function getFilesFromArgs(
    chainType: string,
    knowledgeBase: string,
    model: string
): {
    examFile: string;
    infoFile: string;
    examFilename: string;
    infoFilename: string;
}[] {
    try {
        const baseDir = process.cwd();
        const examDirectory = `${baseDir}/generations/${chainType}/${knowledgeBase}/${model}`;
        const files = readdirSync(examDirectory);

        const examFiles = files.filter((file) => file.endsWith(".md"));
        const infoFiles = files.filter((file) => file.endsWith(".json"));

        if (examFiles.length === 0) {
            throw new Error(`No exam files found in ${examDirectory}`);
        }

        if (examFiles.length !== infoFiles.length) {
            throw new Error(
                `Currupt generation folder. Number of exam files (${examFiles.length}) does not match number of info files (${infoFiles.length}) in ${examDirectory}`
            );
        }

        return examFiles.map((examFile) => {
            const examBaseName = examFile.replace(/\.md$/, "");
            const infoFile = infoFiles.find((file) =>
                file.startsWith(examBaseName)
            );

            if (!infoFile) {
                throw new Error(
                    `Missing info file for ${examFile} in ${examDirectory}`
                );
            }

            return {
                examFile: `${examDirectory}/${examFile}`,
                infoFile: `${examDirectory}/${infoFile}`,
                examFilename: examFile,
                infoFilename: infoFile,
            };
        });
    } catch (error) {
        throw new Error(
            `Failed to read exam files: ${(error as Error).message}`
        );
    }
}

function extractReferenceSolutionFromFile(filename: string): string[] {
    const fileContents = readFileSync(filename, "utf-8");
    const referenceSolutions = [
        ...fileContents.matchAll(/### Fasit\s*```python\s*([\s\S]*?)```/g),
    ].map((match) => match[1].trim());

    if (referenceSolutions.length === 0) {
        throw new Error(`No reference solution found in ${filename}`);
    }

    return referenceSolutions;
}
