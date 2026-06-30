import { createInterface } from "node:readline/promises";
import { stdin as input, stdout as output } from "node:process";
import type {
  QuestionnaireQuestion,
  QuestionnaireRunnerInput
} from "../agents/csm_health_orchestrator/types.ts";

export async function runCliQuestionnaire(inputData: QuestionnaireRunnerInput): Promise<Record<string, unknown>> {
  const rl = createInterface({ input, output });
  const answers: Record<string, unknown> = {};

  try {
    console.log("");
    console.log(`CSM 健康度评分问卷（${inputData.stage}）`);
    console.log("请先完成选择题，然后 Agent 才会调用提取与评分技能。");
    console.log("");
    printQuestionnairePreview(inputData.questions);
    console.log("请根据以上完整问卷开始作答。");
    console.log("");

    for (const question of inputData.questions) {
      answers[question.id] = await askQuestion(rl, question);
      console.log("");
    }
  } finally {
    rl.close();
  }

  return answers;
}

function printQuestionnairePreview(questions: QuestionnaireQuestion[]): void {
  console.log("完整问卷：");
  questions.forEach((question, questionIndex) => {
    const multiHint = question.type === "multi" ? "（可多选）" : "";
    console.log(`${questionIndex + 1}. ${question.text}${multiHint}`);
    question.options.forEach((option, optionIndex) => {
      console.log(`   ${optionIndex + 1}. ${option.label} (${option.value})`);
    });
  });
  console.log("");
}

async function askQuestion(
  rl: ReturnType<typeof createInterface>,
  question: QuestionnaireQuestion
): Promise<string | string[]> {
  console.log(question.text);
  question.options.forEach((option, index) => {
    console.log(`  ${index + 1}. ${option.label} (${option.value})`);
  });

  const hint = question.type === "multi"
    ? "请输入选项编号，多个用英文逗号分隔："
    : "请输入选项编号：";

  while (true) {
    const raw = (await rl.question(hint)).trim();
    const parsed = parseSelection(raw, question);
    if (parsed !== undefined) return parsed;
    console.log("输入无效，请重新选择。");
  }
}

function parseSelection(raw: string, question: QuestionnaireQuestion): string | string[] | undefined {
  const indexes = raw
    .split(",")
    .map((item) => Number(item.trim()))
    .filter((item) => Number.isInteger(item));

  if (question.type === "single") {
    if (indexes.length !== 1) return undefined;
    return question.options[indexes[0] - 1]?.value;
  }

  if (indexes.length === 0) return undefined;
  const values = indexes.map((index) => question.options[index - 1]?.value);
  if (values.some((value) => value === undefined)) return undefined;
  return [...new Set(values)] as string[];
}
