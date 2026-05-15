import type { ExamGenerator, ExamQuestion } from "@/types";
import chalk from "chalk";
import logUpdate from "log-update";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import * as readline from "node:readline";

const SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"];
const INFO_LINES = 5;
const GEN_LINES = 3;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const wordWrap = (text: string, width: number): string[] => {
    const words = text.split(" ");
    const lines: string[] = [];
    let current = "";

    for (const word of words) {
        if ((current + " " + word).trimStart().length > width) {
            if (current) lines.push(current);
            current = word;
        } else {
            current = current ? `${current} ${word}` : word;
        }
    }
    if (current) lines.push(current);
    return lines;
};

function askForFileName(prompt: string): Promise<string> {
    const rl = readline.createInterface({
        input: process.stdin,
        output: process.stdout,
    });

    return new Promise((resolve) => {
        rl.question(prompt, (answer) => {
            rl.close();
            resolve(answer.trim());
        });
    });
}

export const generateExam = async (
    numExams: number,
    filename: string,
    examGenerator: ExamGenerator,
    generatorName: string,
    knowledgeBaseVersion: string,
    model: string
) => {
    const courseCode = "TDT4109";
    let currentFileName = filename;
    while (verifyNoFileConflict(currentFileName, numExams)) {
        console.log(
            chalk.red(
                `A file with the specified filename already exists. Please choose a different filename.`
            )
        );

        currentFileName = await askForFileName(
            chalk.yellow("Enter a new filename: ")
        );
    }

    for (let currentExam = 0; currentExam < numExams; currentExam++) {
        const infoLines: string[] = [];
        let currentGeneration = "";
        let spinnerFrame = 0;
        let currentAction = "Starting...";

        const width = process.stdout.columns ?? 80;
        const divider = chalk.dim("─".repeat(width));
        const generationDividerText = "LLM Output";
        const generationDivider = chalk.dim(
            `── ${generationDividerText} ${"─".repeat(
                Math.max(0, width - generationDividerText.length - 4)
            )}`
        );

        const spinnerInterval = setInterval(() => {
            spinnerFrame = (spinnerFrame + 1) % SPINNER_FRAMES.length;
            render();
        }, 80);

        const render = () => {
            const spinner = chalk.cyan(SPINNER_FRAMES[spinnerFrame]);

            const paddedInfo = [
                ...infoLines.slice(-INFO_LINES),
                ...new Array(Math.max(0, INFO_LINES - infoLines.length)).fill(
                    ""
                ),
            ];

            const wrapped = wordWrap(currentGeneration, width - 2);
            const paddedGen = [
                ...wrapped.slice(-GEN_LINES),
                ...new Array(Math.max(0, GEN_LINES - wrapped.length)).fill(""),
            ].map((l) => chalk.dim(l));

            logUpdate(
                [
                    `${spinner} ${chalk.bold.cyan(`Generating exam ${currentExam + 1}/${numExams}`)}`,
                    chalk.dim(`   ${currentAction}`),
                    divider,
                    ...paddedInfo,
                    generationDivider,
                    ...paddedGen,
                ].join("\n")
            );
        };

        const log = (line: string, action?: string) => {
            infoLines.push(line);
            if (action) currentAction = action;
            render();
        };

        render();

        const { exam, generationInfo } = await examGenerator({
            courseCode,
            model,
            onGenerationEvent(event) {
                if (event.type === "toolUseStart") {
                    log(
                        chalk.yellow(`${event.toolName}  "${event.query}"`),
                        `Using tool: ${event.toolName}`
                    );
                    return;
                }
                if (event.type === "toolUseEnd") {
                    const results =
                        "numResults" in event
                            ? ` · ${event.numResults} results`
                            : "";
                    log(chalk.yellow(`✔  ${event.toolName}${results}`));
                    return;
                }
                if (event.type === "textGeneration") {
                    currentGeneration += event.text ?? "";
                    render();
                    return;
                }
                if (event.type === "textGenerationEnd") {
                    currentGeneration = "";
                    log(
                        chalk.blue("Text generation complete"),
                        "Processing..."
                    );
                    return;
                }
                if (event.type === "critiqueStart") {
                    log(
                        chalk.magenta("Critique phase started"),
                        "Running critique..."
                    );
                    return;
                }
                if (event.type === "critiqueEnd") {
                    log(
                        chalk.magenta(
                            `Critique complete · passes: ${event.passes}`
                        )
                    );
                    return;
                }

                if (event.type === "codeValid") {
                    const validity = event.isValid
                        ? chalk.green("valid")
                        : chalk.red("invalid");
                    log(chalk.magenta(`Proposed answer is ${validity} code.`));
                    return;
                }

                if (event.type === "error") {
                    log(
                        chalk.red(`✖  Error: ${event.errorMessage}`),
                        "Error occurred"
                    );
                    return;
                }
            },
        });

        saveExamToFile(
            exam.questions,
            exam.introduction,
            exam.datastructure,
            `${currentFileName}_${currentExam + 1}.md`,
            generatorName,
            knowledgeBaseVersion,
            model
        );
        saveExamInfoToFile(
            generationInfo,
            `${currentFileName}_${currentExam + 1}_generation_info.json`,
            generatorName,
            knowledgeBaseVersion,
            model
        );

        if (currentExam < numExams - 1) {
            const delayMs = 90000; // 30–60 sek
            log(
                chalk.green(
                    `Exam ${currentExam + 1} saved to ${currentFileName}_${currentExam + 1}.md `
                ) +
                    chalk.green.dim(
                        `(info to ${currentFileName}_${currentExam + 1}_generation_info.json). `
                    ) +
                    chalk.green("Starting next exam..."),
                "Starting next exam..."
            );
            await sleep(delayMs);
        }

        clearInterval(spinnerInterval);
    }

    logUpdate.done();
    console.log(chalk.green("Done!"));
};

const verifyNoFileConflict = (filename: string, numExams: number) => {
    for (let i = 0; i < numExams; i++) {
        if (checkForFileConflicts(`${filename}_${i + 1}.md`)) {
            return true;
        }
        if (
            checkForFileConflicts(`${filename}_${i + 1}_generation_info.json`)
        ) {
            return true;
        }
    }

    return false;
};

const checkForFileConflicts = (filename: string) => {
    const baseDir = process.cwd();
    const fullPath = `${baseDir}/generations/${filename}`;
    if (existsSync(fullPath)) {
        return true;
    }

    return false;
};

const saveExamInfoToFile = (
    generationInfo: any,
    filename: string,
    generatorName: string,
    knowledgeBaseVersion: string,
    model: string
) => {
    const text = JSON.stringify(generationInfo, null, 2);
    saveToFile(text, filename, generatorName, knowledgeBaseVersion, model);
};

const saveExamToFile = (
    exam: ExamQuestion[],
    introduction: string,
    datastructure: string,
    filename: string,
    generatorName: string,
    knowledgeBaseVersion: string,
    model: string
) => {
    const text = exam.map((q) => {
        return [
            `# ${q.questionTitle}`,
            q.questionText,
            "",
            "```python",
            "Svar her",
            "```",
            "",
            "### Fasit",
            "```python",
            q.solution,
            "```",
        ].join("\n");
    });

    saveToFile(
        [introduction, "", datastructure, "", ...text].join("\n\n"),
        filename,
        generatorName,
        knowledgeBaseVersion,
        model
    );
};

const saveToFile = (
    text: string,
    filename: string,
    generatorName: string,
    knowledgeBaseVersion: string,
    model: string
) => {
    const modelName = model.split("/")[0];
    const baseDir = process.cwd();
    const outputDir = `${baseDir}/generations/${generatorName}/${knowledgeBaseVersion}/${modelName}`;
    const fullPath = `${outputDir}/${filename}`;

    // Create the output directory if it does not exist yet
    mkdirSync(outputDir, { recursive: true });
    writeFileSync(fullPath, text);
};
