// The agent tools' descriptions for a list of calls (the board's chat, the log's sessions): null
// until they are read, asked once `isOn`; none when they cannot be read, and a row then says its
// tool's name.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { NO_TOOLS, agentTools } from "../lib/agent_tools.js";
import type { AgentTools } from "../lib/agent_tools.js";

export function useAgentTools(isOn = true): AgentTools | null {
  const [tools, setTools] = useState<AgentTools | null>(null);
  useEffect(() => {
    if (isOn && !tools) agentTools().then(setTools, () => setTools(NO_TOOLS));
  }, [isOn]);
  return tools;
}
