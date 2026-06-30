import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

export function resolvePythonExecutable(): string {
  const candidates = [
    process.env.PYTHON_EXECUTABLE,
    process.env.PYTHON,
    join(
      homedir(),
      ".cache",
      "codex-runtimes",
      "codex-primary-runtime",
      "dependencies",
      "python",
      "python.exe"
    ),
    "python3",
    "python",
    "py"
  ];

  return candidates.find((candidate) => candidate && shouldUseCandidate(candidate)) ?? "python";
}

function shouldUseCandidate(candidate: string): boolean {
  if (candidate.includes("\\") || candidate.includes("/")) {
    return existsSync(candidate);
  }
  return true;
}
