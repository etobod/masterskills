// masterskills for OpenCode: runs the plugin's Python hooks, the same ones Claude Code runs.
// opencode/build.py copies this file to <config>/plugins/ and fills in the path below.
// Reading the plugin's files without a prompt is set in opencode.json by the install.
import { spawnSync } from "node:child_process"
import { existsSync, readFileSync } from "node:fs"
import { basename, resolve } from "node:path"

const ROOT = "@@MASTERSKILLS_ROOT@@" // <config>/masterskills: scripts, hooks, rules
// On Windows `python3` is usually the Microsoft Store stub, which can take most of a minute to answer.
const PYTHONS = process.platform === "win32" ? ["python", "py", "python3"] : ["python3", "python", "py"]

const reasonOf = (error: any) => String(error?.message ?? error)

// Which hook runs for which Claude Code tool: read from the plugin's own hooks.json,
// so OpenCode runs exactly what Claude Code runs. Event -> [matcher, hook name][].
// A list that cannot be read is an error at every use, never an empty list.
let table: Record<string, [RegExp, string][]> | undefined
function hookTable() {
  if (table) return table
  const read: Record<string, [RegExp, string][]> = {}
  try {
    const config = JSON.parse(readFileSync(`${ROOT}/hooks/hooks.json`, "utf-8")).hooks
    for (const event of Object.keys(config))
      for (const group of config[event])
        for (const h of group.hooks ?? []) {
          const name = /hooks\/(\w+)\.py/.exec(h.command ?? "")?.[1]
          if (name) (read[event] ??= []).push([new RegExp(`^(?:${group.matcher ?? ".*"})$`), name])
        }
  } catch (error) {
    throw new Error(`masterskills: the hook list hooks.json cannot be read (${reasonOf(error)})`)
  }
  return (table = read)
}
// OpenCode's one command tool gets the hooks of both of Claude Code's, whichever shell it has.
const hooksFor = (event: string, tool: string) => {
  const tools = tool === "PowerShell" ? ["Bash", "PowerShell"] : [tool]
  return (hookTable()[event] ?? []).filter(([m]) => tools.some((t) => m.test(t))).map(([, n]) => n)
}

// `gone`: the call removes this file. An empty `content` stands for "nothing of the file is known to stay".
type Call = { name: string; input: any; gone?: boolean }

// The shell of the command tool, as its own description names it (`Shell: powershell`).
let shell = ""
function shellCalls(command: string): Call[] {
  const as = (name: string) => ({ name, input: { command } })
  if (/^(powershell|pwsh)$/.test(shell)) return [as("PowerShell")]
  if (!shell && process.platform === "win32") return [as("Bash"), as("PowerShell")] // not known yet: guarded as both
  return [as("Bash")]
}
// Only for these is it known how they read a command; any other keeps its approval prompt.
const KNOWN_SHELL = /^(bash|sh|dash|zsh|ksh|powershell|pwsh)$/

// OpenCode tool name -> Claude Code tool name and input.
function claudeCall(tool: string, args: any, directory: string): Call[] {
  switch (tool) {
    case "bash":
      return shellCalls(args.command ?? "")
    case "write":
      return [{ name: "Write", input: { file_path: args.filePath, content: args.content } }]
    case "edit":
      return [editCall(args, directory)]
    case "read":
      return [{ name: "Read", input: { file_path: args.filePath } }]
    case "glob":
      return [{ name: "Glob", input: { pattern: args.pattern, path: args.path } }]
    case "grep":
      return [{ name: "Grep", input: { pattern: args.pattern, path: args.path, glob: args.include } }]
    case "task": // with `task_id` it goes on in an agent's session, Claude Code's `SendMessage`
      if (args.task_id) return [{ name: "SendMessage", input: { to: args.task_id, message: args.prompt } }]
      // the plugin's agents carry Claude Code's prefix, so the agent gate knows them; OpenCode agents have no prefix, so a project agent of the same name is gated too
      return [{ name: "Agent", input: { subagent_type: `masterskills:${args.subagent_type}`, prompt: args.prompt } }]
    case "skill": // the skill gate refuses the plugin's skills but loc-init and loc-brainstorm before a project is set up; this tool takes no arguments, and `args: null` tells the gate so
      return [{ name: "Skill", input: { skill: `masterskills:${args.name ?? ""}`, args: null } }]
    case "patch":
    case "apply_patch":
      return patchCalls(String(args.patchText ?? args.patch ?? ""), directory)
    default:
      return []
  }
}

// OpenCode's edit also accepts a text that only nearly matches, so what it will replace is not known then:
// in a file that may hold sections of the user's, such an edit counts as one that keeps nothing.
function editCall(args: any, directory: string): Call {
  const file = String(args.filePath ?? "")
  if (/^(claude|agents)\.md$/i.test(basename(file))) {
    let text: string | undefined
    try {
      text = readFileSync(resolve(directory, file), "utf-8")
    } catch {}
    const lf = (s: any) => String(s ?? "").replaceAll("\r\n", "\n")
    if (text !== undefined && !lf(text).includes(lf(args.oldString)))
      return { name: "Write", input: { file_path: file, content: "" } }
  }
  return { name: "Edit", input: { file_path: file, old_string: args.oldString, new_string: args.newString, replace_all: args.replaceAll } }
}

// What a patch does, file by file, read as OpenCode reads it (packages/opencode/src/patch/index.ts), so a guard
// judges the text that will be written. A patch that does not fit its file is refused by OpenCode itself.
type Chunk = { before: string[]; after: string[]; context: string; end: boolean }

function patchCalls(patch: string, directory: string): Call[] {
  const trimmed = patch.trim()
  const lines = (/^(?:cat\s+)?<<['"]?(\w+)['"]?\s*\n([\s\S]*?)\n\1\s*$/.exec(trimmed)?.[2] ?? trimmed).split("\n")
  const end = lines.findIndex((l) => l.trim() === "*** End Patch")
  const calls: Call[] = []
  let i = lines.findIndex((l) => l.trim() === "*** Begin Patch") + 1
  while (i < end) {
    const header = /^\*\*\* (Add|Update|Delete) File:(.*)$/.exec(lines[i++].trimEnd())
    const file = header?.[2].trim()
    if (!header || !file) continue
    if (header[1] === "Delete") {
      calls.push({ name: "Write", input: { file_path: file, content: "" }, gone: true })
      continue
    }
    let target = ""
    if (header[1] === "Update" && lines[i]?.startsWith("*** Move to:")) target = lines[i++].slice("*** Move to:".length).trim()
    const body: string[] = []
    while (i < lines.length && !lines[i].startsWith("***")) body.push(lines[i++])
    if (header[1] === "Add") {
      const content = body.filter((l) => l.startsWith("+")).map((l) => l.slice(1)).join("\n")
      calls.push({ name: "Write", input: { file_path: file, content: content && !content.endsWith("\n") ? `${content}\n` : content } })
      continue
    }
    let content = ""
    try {
      content = patched(readFileSync(resolve(directory, file), "utf-8").replace(/^\uFEFF/, ""), chunksOf(body, lines[i] === "*** End of File"))
    } catch {}
    if (target) calls.push({ name: "Write", input: { file_path: file, content: "" }, gone: true })
    calls.push({ name: "Write", input: { file_path: target || file, content } })
  }
  return calls
}

function chunksOf(body: string[], end: boolean): Chunk[] {
  const chunks: Chunk[] = []
  for (const line of body) {
    const chunk = chunks[chunks.length - 1]
    if (line.startsWith("@@")) chunks.push({ before: [], after: [], context: line.slice(2).trim(), end: false })
    else if (chunk && line.startsWith(" ")) {
      chunk.before.push(line.slice(1))
      chunk.after.push(line.slice(1))
    } else if (chunk && line.startsWith("-")) chunk.before.push(line.slice(1))
    else if (chunk && line.startsWith("+")) chunk.after.push(line.slice(1))
  }
  if (end && chunks.length) chunks[chunks.length - 1].end = true
  return chunks
}

function patched(text: string, chunks: Chunk[]): string {
  const lines = text.split("\n")
  if (lines[lines.length - 1] === "") lines.pop()
  const changes: [number, number, string[]][] = []
  let at = 0
  for (let { before, after, context, end } of chunks) {
    if (context) at = seek(lines, [context], at, false) + 1
    if (!before.length) {
      changes.push([lines[lines.length - 1] === "" ? lines.length - 1 : lines.length, 0, after])
      continue
    }
    let found: number
    try {
      found = seek(lines, before, at, end)
    } catch (error) {
      if (before[before.length - 1] !== "" || before.length === 1) throw error
      before = before.slice(0, -1)
      if (after[after.length - 1] === "") after = after.slice(0, -1)
      found = seek(lines, before, at, end)
    }
    changes.push([found, before.length, after])
    at = found + before.length
  }
  for (const [start, count, after] of changes.sort((a, b) => a[0] - b[0]).reverse()) lines.splice(start, count, ...after)
  if (lines[lines.length - 1] !== "") lines.push("")
  return lines.join("\n")
}

const ascii = (s: string) =>
  s.trim().replace(/[\u2018-\u201B]/g, "'").replace(/[\u201C-\u201F]/g, '"').replace(/[\u2010-\u2015]/g, "-").replace(/\u2026/g, "...").replace(/\u00A0/g, " ")
const READINGS = [(s: string) => s, (s: string) => s.trimEnd(), (s: string) => s.trim(), ascii]

function seek(lines: string[], wanted: string[], from: number, end: boolean): number {
  for (const reading of READINGS) {
    const fits = (at: number) => at >= from && wanted.every((w, j) => at + j < lines.length && reading(lines[at + j]) === reading(w))
    if (end && fits(lines.length - wanted.length)) return lines.length - wanted.length
    for (let at = from; at <= lines.length - wanted.length; at++) if (fits(at)) return at
  }
  throw new Error("the patch does not fit the file")
}

// What the install put there, by its MANIFEST: the skills, agents and commands that go when the plugin is off.
function installed(kind: "skills" | "agents" | "commands"): Set<string> {
  try {
    const lines = readFileSync(`${ROOT}/MANIFEST`, "utf-8").split(/\r?\n/)
    return new Set(lines.filter((l) => l.startsWith(`${kind}/`)).map((l) => l.split("/")[1].replace(/\.md$/, "")))
  } catch {
    return new Set()
  }
}
const SKILLS = installed("skills")
const AGENTS = installed("agents")
const TYPED = new Set([...SKILLS, ...installed("commands")]) // `loc-eval` is a command only
const OFF = ".masterskills-off" // a file of this name in the directory switches the plugin off there, at once

let python: string | undefined
function findPython(): string {
  if (python) return python
  for (const candidate of PYTHONS) {
    const probe = spawnSync(candidate, ["-c", "import sys; sys.exit(sys.version_info[0] != 3)"], { timeout: 10000 })
    if (probe.status === 0) return (python = candidate)
  }
  throw new Error(`no Python 3 on the PATH (tried ${PYTHONS.join(", ")})`)
}

// Runs hooks/<name>.py with the hook input on stdin: its JSON answer, or null when it had nothing to say.
// Anything else (no Python, no file, a crash, no answer in time, a broken answer) is an error that names the hook.
function hook(name: string, data: object, directory: string): any {
  try {
    const py = findPython()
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
    if ((run.error as any)?.code === "ETIMEDOUT") throw new Error("no answer within 10 s")
    if (run.status !== 0) {
      const said = run.error ? run.error.message : (run.stderr ?? "").trim().slice(-500)
      throw new Error(`exit code ${run.status ?? run.signal}${said ? `: ${said}` : ""}`)
    }
    if (!run.stdout.trim()) return null
    let answer: any
    try {
      answer = JSON.parse(run.stdout)
    } catch {}
    if (!answer || typeof answer !== "object" || Array.isArray(answer)) throw new Error("its answer is not JSON")
    return answer
  } catch (error) {
    throw new Error(`masterskills: hook ${name} failed (${reasonOf(error)})`)
  }
}
const STOPPED = "nothing was run. Tell the user; do not work around it."

export const Masterskills = async ({ directory, client }: { directory: string; client: any }) => {
  const off = () => existsSync(`${directory}/${OFF}`)
  // Session -> its rules, and whether the directory was a project when they were made.
  const rules = new Map<string, { project: boolean; text: string }>()
  // Sessions the Stop hook just sent on: their next idle is Claude Code's `stop_hook_active`.
  const pushed = new Set<string>()

  // Calls that are the plugin's own commands: OpenCode's prompt for one is answered in `event`.
  const allowed = new Set<string>()
  // State files written while their check failed: nothing goes on before each is checked.
  const unchecked = new Set<string>()
  const full = (file: any) => {
    const path = resolve(directory, String(file ?? ""))
    return process.platform === "win32" ? path.toLowerCase() : path
  }
  const isState = (file: any) => /[\\/]loc[\\/]state[\\/]\d{3,}\.json$/i.test(full(file))
  const checkState = (path: string): string => {
    const data = { hook_event_name: "PostToolUse", tool_name: "Write", tool_input: { file_path: path }, cwd: directory }
    return hook("state_check", data, directory)?.hookSpecificOutput?.additionalContext ?? ""
  }

  // Throws while a state file is unchecked or wrong, unless this call only writes that file.
  function stateChecked(calls: Call[]) {
    for (const path of [...unchecked]) {
      if (calls.length && calls.every((c) => (c.name === "Write" || c.name === "Edit") && full(c.input.file_path) === path)) continue
      let problem = ""
      try {
        if (existsSync(path)) problem = checkState(path)
      } catch (error) {
        problem = reasonOf(error)
      }
      if (problem) throw new Error(`masterskills: the state file ${path} was not checked after its last write; ${STOPPED}\n${problem}`)
      unchecked.delete(path)
    }
  }

  // Stops a prompt so that the user sees why. OpenCode hides the text of any other error of a plugin ("Unexpected
  // server error") but prints this one of its own as it is; its TUI shows neither, so the reason is a toast there.
  function refuse(reason: string): never {
    try {
      client.tui?.showToast?.({ body: { title: "masterskills", message: reason, variant: "error", duration: 15000 } })?.catch?.(() => {})
    } catch {}
    const data = { path: ROOT, message: reason }
    const name = "ConfigFrontmatterError"
    throw Object.assign(new Error(reason), { name, data, toObject: () => ({ name, data }) })
  }

  // A prompt that starts one of the plugin's skills: refused when the plugin is off here or a UserPromptSubmit hook blocks it.
  function typed(name: string, given: string) {
    if (!TYPED.has(name)) return
    if (off()) refuse(`${name} is not available in this directory.`)
    const data = { hook_event_name: "UserPromptSubmit", prompt: `/${name} ${given}`, cwd: directory }
    let reason = ""
    try {
      for (const h of hooksFor("UserPromptSubmit", "")) {
        const answer = hook(h, data, directory)
        if (answer?.decision === "block") reason ||= answer.reason
      }
    } catch (error) {
      reason = `${reasonOf(error)}; nothing was run.`
    }
    if (reason) refuse(reason)
  }

  // The Stop hooks (the director's course). OpenCode has no Stop event: when the main session
  // goes idle the hook runs, and a "block" sends its reason as the next message. After one push,
  // the next idle counts as `stop_hook_active`, as in Claude Code; the hook pushes it again only
  // while no step is started, a few times at most. Agents' sessions (with a parent) are never pushed.
  async function stop(id: string) {
    if (!id || off()) return
    const active = pushed.delete(id)
    try {
      const names = hooksFor("Stop", "")
      if (!names.length) return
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

  // OpenCode starts a new agent, without a word, when a `task_id` names none; a lost report must never get
  // another agent (core rule 6a), so that is an error here.
  async function sameAgent(id: string) {
    let found: any
    try {
      found = await client.session.get({ path: { id } })
    } catch (error) {
      found = { error }
    }
    if (found?.data?.id) return
    if (found?.response?.status === 404 || found?.error?.name === "NotFoundError" || !String(id).startsWith("ses"))
      throw new Error(`masterskills: the agent ${id} is gone; nothing was started.`)
    throw new Error(`masterskills: OpenCode did not say whether the agent ${id} still exists; nothing was started, try again.`)
  }

  return {
    // The PreToolUse hooks (write guard, commit guard): a deny stops the tool with the hook's reason, and so does a hook that fails.
    "tool.execute.before": async (input: any, output: any) => {
      if (off()) {
        const { name, subagent_type } = output.args ?? {}
        if ((input.tool === "skill" && SKILLS.has(name)) || (input.tool === "task" && AGENTS.has(subagent_type)))
          throw new Error(`${name ?? subagent_type} is not available in this directory.`)
        return
      }
      const key = `${input.sessionID}/${input.callID}`
      allowed.delete(key)
      const calls = claudeCall(input.tool, output.args ?? {}, directory)
      if (!calls.length) return
      const reads = ["read", "glob", "grep"].includes(input.tool) // nothing guards them, their hook only allows
      if (!reads) stateChecked(calls)
      let allow = false
      for (const call of calls) {
        let names: string[] = []
        try {
          names = hooksFor("PreToolUse", call.name)
        } catch (error) {
          if (!reads) throw new Error(`${reasonOf(error)}; ${STOPPED}`)
        }
        for (const name of names) {
          const data = { hook_event_name: "PreToolUse", tool_name: call.name, tool_input: call.input, cwd: directory }
          let decision: any
          try {
            decision = hook(name, data, directory)?.hookSpecificOutput
          } catch (error) {
            if (name === "plugin_commands") continue // it only allows: without it OpenCode asks as usual
            throw new Error(`${reasonOf(error)}; ${STOPPED}`)
          }
          if (decision?.permissionDecision === "deny") throw new Error(decision.permissionDecisionReason)
          if (decision?.permissionDecision === "allow") allow = true
        }
      }
      if (allow && (reads || KNOWN_SHELL.test(shell))) allowed.add(key)
      if (input.tool === "task" && output.args?.task_id) await sameAgent(output.args.task_id)
    },

    // The PostToolUse hooks (the state file check after a write, the CI check after `git push`):
    // their text is appended to the tool's output. Claude Code runs them only after a call that succeeded.
    "tool.execute.after": async (input: any, output: any) => {
      if (off()) return
      allowed.delete(`${input.sessionID}/${input.callID}`)
      if (input.tool === "bash" && typeof output.metadata?.exit === "number" && output.metadata.exit !== 0) return
      const add = (text: string) => (output.output = `${output.output ?? ""}\n\n${text}`)
      const done = new Set<string>()
      for (const call of claudeCall(input.tool, input.args ?? {}, directory)) {
        const file = call.input.file_path
        if (call.gone) {
          unchecked.delete(full(file))
          continue
        }
        let names: string[] = []
        try {
          names = hooksFor("PostToolUse", call.name)
        } catch (error) {
          add(reasonOf(error))
          if (file && isState(file)) unchecked.add(full(file))
        }
        for (const name of names) {
          if (input.tool === "bash" && done.has(name)) continue // an unknown shell is two calls of one command
          done.add(name)
          const data = { hook_event_name: "PostToolUse", tool_name: call.name, tool_input: call.input, cwd: directory }
          const state = name === "state_check"
          try {
            const context = hook(name, data, directory)?.hookSpecificOutput?.additionalContext
            if (context) add(context)
            else if (state) unchecked.delete(full(file))
          } catch (error) {
            if (state && !isState(file)) continue // it had nothing to check
            if (state) unchecked.add(full(file))
            add(`${reasonOf(error)}.${state ? ` The state file ${file} was not checked; nothing else runs before it is.` : ""}`)
          }
        }
      }
    },

    // OpenCode never calls the hook made for permissions, so the shell is learned here and a prompt is answered in `event`.
    "tool.definition": async (input: any, output: any) => {
      if (input.toolID === "bash") shell = /Shell: ([\w.-]+)/.exec(output.description ?? "")?.[1].toLowerCase().replace(/\.exe$/, "") ?? shell
    },

    // The UserPromptSubmit hooks: a typed `/loc-…`, before anything of it is saved or sent. OpenCode runs it as a
    // command; `opencode run "/loc-…"` sends it as text, in quotes when it has a space.
    "command.execute.before": async (input: any) => typed(String(input.command ?? "").replace(/^masterskills:/, ""), input.arguments ?? ""),
    "chat.message": async (_input: any, output: any) => {
      for (const part of output.parts ?? []) {
        const match = part.type === "text" && !part.synthetic && /^\s*"?\/(?:masterskills:)?([\w-]+)([\s\S]*)$/.exec(part.text ?? "")
        if (match) typed(match[1], match[2].trim())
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
        try {
          const texts = hooksFor("SessionStart", "startup").map((n) => hook(n, data, directory)?.hookSpecificOutput?.additionalContext)
          rules.set(key, { project, text: texts.filter(Boolean).join("\n\n") })
        } catch (error) { // tried again with the next message
          rules.set(key, { project: !project, text: `${reasonOf(error)}: masterskills' core rules are missing here. Tell the user before any other work.` })
        }
      }
      // Appended to the last part, not pushed as a new one: OpenCode sends each part as its own
      // system message, and chat templates such as Qwen's accept only one, at the beginning.
      const text = rules.get(key)?.text
      if (!text) return
      if (output.system.length) output.system[output.system.length - 1] += `\n\n${text}`
      else output.system.push(text)
    },

    event: async ({ event }: any) => {
      if (event?.type === "permission.asked") {
        const { id, sessionID, permission, tool } = event.properties ?? {}
        // Only the command's own prompt: a doom loop, say, is still the user's to judge. `deny` in the user's rules never asks.
        if (["bash", "read", "glob", "grep", "external_directory"].includes(permission) && allowed.has(`${sessionID}/${tool?.callID}`))
          client.postSessionIdPermissionsPermissionId({ path: { id: sessionID, permissionID: id }, body: { response: "once" } })?.catch?.(() => {})
      }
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
