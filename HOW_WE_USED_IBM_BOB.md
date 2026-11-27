# How we used IBM Bob

1. **Ask mode** – Bob read `README` and `BOB_PROJECT_BRIEF.md` and summarised the project, the agents, their tools and the acceptance tests.
2. **Plan mode** – Bob compared the brief with the code in `tools/` and `agents/` and listed four gaps before changing anything.
3. **Agent mode** – Bob applied the fixes. We reviewed and approved every edit, then Bob ran `python test_tools.py` until `ALL TESTS PASSED`.
4. **ADK compatibility** – Bob ran `orchestrate --help`, `orchestrate tools import --help` and `orchestrate agents import --help` and checked the YAML fields and `@tool` imports.
5. **Cloud fix** – when the tools failed in watsonx Orchestrate, Bob traced the cause (one tool calling another) and moved shared logic into private helper functions. The rule "no tool calls another tool" is now part of the tests.
6. **Extension** – with `BOB_PROMPT_report_writer.md`, Bob added the Report Writer Agent and the `inspection_report` tool, and linked it as a collaborator of the Maintenance Decision Agent.
7. **App integration** – Bob placed the watsonx Orchestrate embedded agent inline in the app's "Agents at work" section (no floating chatbot), keeping an offline version.
8. **Deployment** – Bob's terminal ran the ADK commands to import the 12 tools and deploy the 3 agents.
