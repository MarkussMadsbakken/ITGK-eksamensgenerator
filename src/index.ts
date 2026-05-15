import "dotenv/config";
import { Argument, Command } from "commander";
import type { ExamGenerator } from "./types";
import { generateExam } from "./cli/generate";
import {
  seedCourseKnowledge,
  seedExamsOnly,
  seedNothing,
} from "../qdrant/seed";

const program = new Command();
const generate = program.command("generate").description("Generate exams");

const createGenerateCommand = async (
  name: string,
  description: string,
  examGenerator: ExamGenerator,
  generatorName: string,
) => {
  return generate
    .command(name)
    .description(description)
    .addArgument(
      new Argument("<knowledge-base>", "Knowledge base version to use").choices(
        ["all-knowledge", "exams-knowledge", "no-knowledge"],
      ),
    )
    .addArgument(
      new Argument("<model>", "Language model to use").choices([
        "kimi",
        "openai",
        "mistral",
      ]),
    )
    .argument("[numExams]", "Number of exams to generate", "1")
    .argument(
      "[filename]",
      "Filename of the generated exam",
      `e${Math.floor(100000 + Math.random() * 900000)}`,
    )
    .action(async (knowledgeBaseArg, modelArg, numExamsArg, filenameArg) => {
      const model = (() => {
        if (modelArg === "kimi") {
          return "moonshotai/Kimi-K2.6";
        } else if (modelArg === "openai") {
          return "openai/gpt-oss-120b";
        } else if (modelArg === "mistral") {
          return "mistralai/Mistral-Large-3-675B-Instruct-2512-NVFP4";
        } else {
          throw new Error(
            "Invalid model. Must be 'kimi', 'openai', or 'mistral'.",
          );
        }
      })();

      switch (knowledgeBaseArg) {
        case "all-knowledge":
          await seedCourseKnowledge();
          break;
        case "exams-knowledge":
          await seedExamsOnly();
          break;
        case "no-knowledge":
          await seedNothing();
          break;
        default:
          throw new Error(
            "Invalid knowledge base version. Must be 'all-knowledge', 'exams-knowledge', or 'no-knowledge'.",
          );
      }

      const numExams = Number.parseInt(String(numExamsArg), 10);

      if (!Number.isFinite(numExams) || numExams < 1) {
        throw new Error("numExams must be a positive integer");
      }

      await generateExam(
        numExams,
        filenameArg,
        examGenerator,
        generatorName,
        knowledgeBaseArg,
        model,
      );
    });
};

const generators: {
  name: string;
  description: string;
  generator: ExamGenerator;
}[] = [
  {
    name: "naive",
    description: "Naive exam generation chain",
    generator: (await import("./completions/naiveGenerationChain"))
      .runExamGenerationChain,
  },
  {
    name: "single-agent",
    description: "Single-agent exam generation chain",
    generator: (await import("./completions/singleAgentExamGeneration"))
      .runExamGenerationChain,
  },
  {
    name: "multi-agent",
    description: "Multi-agent exam generation chain",
    generator: (await import("./completions/examGenerationChain"))
      .runExamGenerationChain,
  },
];

for (const { name, description, generator } of generators) {
  await createGenerateCommand(name, description, generator, name);
}

program
  .command("analyze")
  .description("Analyze generated exams")
  .addArgument(
    new Argument("<type>", "Type of analysis to perform").choices([
      "static",
      "theme",
      "difficulty",
      "solution-validity",
      "function-progression",
      "generation-info",
    ]),
  )
  .action(async (type) => {
    const { analyzeExams } = await import("./cli/analyze");
    await analyzeExams(type);
  });

await program.parseAsync(process.argv);
