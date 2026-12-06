// Oh My Pi (omp) session-start status for the career-intelligence plugin.
//
// Claude Code runs hooks/session-start.json and Cursor reads rules/; Oh My Pi
// loads TypeScript extensions instead (package.json -> "omp.extensions").
// This one does the same job: when a session starts it runs
// `career status --session-start` and hands the output to the agent as a
// hidden message, so it knows the open jobs and next steps before the first
// question. It never writes anything and stays silent if python3 is missing.
import { execFile } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { ExtensionAPI } from "@oh-my-pi/pi-coding-agent";

const PLUGIN_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const CLI = join(PLUGIN_ROOT, "scripts", "career.py");
const TIMEOUT_MS = 60_000;

function sessionStatus(cwd: string): Promise<string> {
	return new Promise(resolve => {
		execFile(
			"python3",
			[CLI, "status", "--session-start"],
			{ cwd, timeout: TIMEOUT_MS, maxBuffer: 1024 * 1024 },
			(error, stdout) => resolve(error ? "" : String(stdout).trim()),
		);
	});
}

export default function careerIntelligence(pi: ExtensionAPI) {
	pi.setLabel("Career Intelligence");

	pi.on("session_start", async (_event, ctx) => {
		// Subagents and advisors do not need the status; the main session has it.
		if (ctx.agent.kind !== "main") return;
		const status = await sessionStatus(ctx.cwd);
		if (!status) return;
		pi.sendMessage(
			{ customType: "career-intelligence.status", content: status, display: false, attribution: "agent" },
			{ deliverAs: "nextTurn" },
		);
	});
}
