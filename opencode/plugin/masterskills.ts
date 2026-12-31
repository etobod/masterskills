// masterskills for OpenCode: runs the plugin's Python hooks, the same ones Claude Code runs.
// opencode/build.py copies this file to <config>/plugins/ and fills in the path below.
// Reading the plugin's files without a prompt is set in opencode.json by the install.
import { spawnSync } from "node:child_process"
import { existsSync, readFileSync } from "node:fs"

const ROOT = "@@MASTERSKILLS_ROOT@@" // <config>/masterskills: scripts, hooks, rules
const PYTHONS = ["python3", "python", "py"]

// Which hook runs for which Claude Code tool: read from the plugin's own hooks.json,
// so OpenCode runs exactly what Claude Code runs. Event -> [matcher, hook name][].
function hookTable(): Record<string, [RegExp, string][]> {
  const table: Record<string, [RegExp, string][]> = {}
  try {
    const config = JSON.parse(readFileSync(`${ROOT}/hooks/hooks.json`, "utf-8")).hooks
    for (const event of Object.keys(config))
      for (const group of config[event])
        for (const h of group.hooks ?? []) {
          const name = /hooks\/(\w+)\.py/.exec(h.command ?? "")?.[1]
          if (name) (table[event] ??= []).push([new RegExp(`^(?:${group.matcher ?? ".*"})$`), name])
        }
  } catch {}
  return table
}
const HOOKS = hookTable()
const hooksFor = (event: string, tool: string) => (HOOKS[event] ?? []).filter(([m]) => m.test(tool)).map(([, n]) => n)

// OpenCode tool name -> Claude Code tool name and input.
function claudeCall(tool: string, args: any): { name: string; input: any }[] {
  switch (tool) {
    case "bash":
      return [{ name: "Bash", input: { command: args.command ?? "" } }]
    case "write":
      return [{ name: "Write", input: { file_path: args.filePath, content: args.content } }]
    case "edit":
      return [{ name: "Edit", input: { file_path: args.filePath, old_string: args.oldString, new_string: args.newString, replace_all: args.replaceAll } }]
    case "read":
      return [{ name: "Read", input: { file_path: args.filePath } }]
    case "glob":
      return [{ name: "Glob", input: { pattern: args.pattern, path: args.path } }]
    case "grep":
      return [{ name: "Grep", input: { pattern: args.pattern, path: args.path } }]
    case "task": // the plugin's agents carry Claude Code's prefix, so the agent gate knows them; OpenCode agents have no prefix, so a project agent of the same name is gated too
      return [{ name: "Agent", input: { subagent_type: `masterskills:${args.subagent_type}`, prompt: args.prompt } }]
    case "skill": // the skill gate refuses the plugin's skills but loc-init and loc-brainstorm before a project is set up; this tool takes no arguments, and `args: null` tells the gate so
      return [{ name: "Skill", input: { skill: `masterskills:${args.name ?? ""}`, args: null } }]
    case "patch":
    case "apply_patch": {
      const text = String(args.patchText ?? args.patch ?? "")
      return [...text.matchAll(/^\*\*\* (?:Add|Update|Delete) File: (.+)$/gm)].map((m) => ({
        name: "Write",
        input: { file_path: m[1].trim() },
      }))
    }
    default:
      return []
  }
}

// What the install put there, by its MANIFEST: the skills and agents that go when the plugin is off.
function installed(kind: "skills" | "agents"): Set<string> {
  try {
    const lines = readFileSync(`${ROOT}/MANIFEST`, "utf-8").split(/\r?\n/)
    return new Set(lines.filter((l) => l.startsWith(`${kind}/`)).map((l) => l.split("/")[1].replace(/\.md$/, "")))
  } catch {
    return new Set()
  }
}
const SKILLS = installed("skills")
const AGENTS = installed("agents")
const OFF = ".masterskills-off" // a file of this name in the directory switches the plugin off there, at once

let python: string | null | undefined
function findPython(): string | null {
  if (python !== undefined) return python
  python = null
  for (const candidate of PYTHONS) {
    const probe = spawnSync(candidate, ["-c", "import sys; sys.exit(sys.version_info[0] != 3)"])
    if (probe.status === 0) {
      python = candidate
      break
    }
  }
  return python
}

// Runs hooks/<name>.py with the hook input on stdin; its JSON output, or null.
function hook(name: string, data: object, directory: string): any {
  const py = findPython()
  if (!py) return null
  const run = spawnSync(py, ["-B", `${ROOT}/hooks/${name}.py`], {
    input: JSON.stringify(data),
    encoding: "utf-8",
    env: {
      ...process.env,
      CLAUDE_PLUGIN_ROOT: ROOT,
      CLAUDE_PROJECT_DIR: directory,
      MASTERSKILLS_PYTHON: py,
      PYTHONIOENCODING: "utf-8",
    },
    timeout: 10000,
  })
  try {
    return run.stdout ? JSON.parse(run.stdout) : null
  } catch {
    return null
  }
}

export const Masterskills = async ({ directory, client }: { directory: string; client: any }) => {
  const off = () => existsSync(`${directory}/${OFF}`)
  // Session -> its rules, and whether the directory was a project when they were made.
  const rules = new Map<string, { project: boolean; text: string }>()
  // Sessions the Stop hook just sent on: their next idle is Claude Code's `stop_hook_active`.
  const pushed = new Set<string>()

  // The Stop hooks (the director's course). OpenCode has no Stop event: when the main session
  // goes idle the hook runs, and a "block" sends its reason as the next message. After one push,
  // the next idle counts as `stop_hook_active`, as in Claude Code; the hook pushes it again only
  // while no step is started, a few times at most. Agents' sessions (with a parent) are never pushed.
  async function stop(id: string) {
    const names = hooksFor("Stop", "")
    if (!id || !names.length || off()) return
    const active = pushed.delete(id)
    try {
      const session = await client.session.get({ path: { id } })
      if (session?.data?.parentID) return
      for (const name of names) {
        const data = { hook_event_name: "Stop", stop_hook_active: active, session_id: id, cwd: directory }
        const output = hook(name, data, directory)
        if (output?.decision !== "block" || !output.reason) continue
        pushed.add(id)
        await client.session.promptAsync({ path: { id }, body: { parts: [{ type: "text", text: output.reason }] } })
        return
      }
    } catch {}
  }

  return {
    // The PreToolUse hooks (write guard, commit guard): a deny stops the tool with the hook's reason.
    "tool.execute.before": async (input: any, output: any) => {
      if (off()) {
        const { name, subagent_type } = output.args ?? {}
        if ((input.tool === "skill" && SKILLS.has(name)) || (input.tool === "task" && AGENTS.has(subagent_type)))
          throw new Error(`${name ?? subagent_type} is not available in this directory.`)
        return
      }
      for (const call of claudeCall(input.tool, output.args ?? {})) {
        for (const name of hooksFor("PreToolUse", call.name)) {
          const data = { hook_event_name: "PreToolUse", tool_name: call.name, tool_input: call.input, cwd: directory }
          const decision = hook(name, data, directory)?.hookSpecificOutput
          if (decision?.permissionDecision === "deny") throw new Error(decision.permissionDecisionReason)
        }
      }
    },

    // The PostToolUse hooks (the state file check after a write, the CI check after `git push`):
    // their text is appended to the tool's output. Claude Code runs them only after a call that succeeded.
    "tool.execute.after": async (input: any, output: any) => {
      if (off()) return
      if (input.tool === "bash" && typeof output.metadata?.exit === "number" && output.metadata.exit !== 0) return
      for (const call of claudeCall(input.tool, input.args ?? {})) {
        for (const name of hooksFor("PostToolUse", call.name)) {
          const data = { hook_event_name: "PostToolUse", tool_name: call.name, tool_input: call.input, cwd: directory }
          const context = hook(name, data, directory)?.hookSpecificOutput?.additionalContext
          if (context) output.output = `${output.output ?? ""}\n\n${context}`
        }
      }
    },

    // The SessionStart hooks (core rules, open inbox): computed once per session, again after compaction
    // and when the directory has become a project (`git init`). Off: the plugin's skills leave the prompt;
    // its agents stay named in the `task` tool, which no hook can change, and are refused above.
    "experimental.chat.system.transform": async (input: any, output: any) => {
      if (off()) {
        for (const [i, part] of output.system.entries())
          output.system[i] = part.replace(/[ \t]*<skill>\s*<name>([^<]*)<\/name>[\s\S]*?<\/skill>\r?\n?/g, (all: string, name: string) =>
            SKILLS.has(name.trim()) ? "" : all)
        return
      }
      const key = input.sessionID ?? ""
      const project = existsSync(`${directory}/.git`)
      if (rules.get(key)?.project !== project) {
        const data = { hook_event_name: "SessionStart", source: "startup", cwd: directory }
        const texts = hooksFor("SessionStart", "startup").map((n) => hook(n, data, directory)?.hookSpecificOutput?.additionalContext)
        rules.set(key, { project, text: texts.filter(Boolean).join("\n\n") })
      }
      // Appended to the last part, not pushed as a new one: OpenCode sends each part as its own
      // system message, and chat templates such as Qwen's accept only one, at the beginning.
      const text = rules.get(key)?.text
      if (!text) return
      if (output.system.length) output.system[output.system.length - 1] += `\n\n${text}`
      else output.system.push(text)
    },

    event: async ({ event }: any) => {
      if (event?.type === "session.compacted") rules.delete(event.properties?.sessionID ?? "")
      if (event?.type === "session.idle") await stop(event.properties?.sessionID ?? "")
    },

    // The skills' commands find the plugin and the project as they do in Claude Code.
    "shell.env": async (_input: any, output: any) => {
      if (off()) return
      output.env.CLAUDE_PLUGIN_ROOT = ROOT
      output.env.CLAUDE_PROJECT_DIR = directory
    },
  }
}
