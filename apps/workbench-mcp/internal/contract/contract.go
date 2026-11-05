// Package contract is what workbench-mcp builds from, generated from schemas/workbench-mcp
// (generate.sh there): tools.json, each tool's words and schemas as a model reads them, and
// types_gen.go, the Go types of the tools' inputs and outputs and of the slice of
// asset-workbench's API the server calls. Neither generated file is tracked.
package contract

import (
	_ "embed"
	"encoding/json"
	"fmt"
)

//go:embed tools.json
var toolsJSON []byte

// Tool is one tool as schemas/workbench-mcp describes it.
type Tool struct {
	Name         string          `json:"name"`
	Description  string          `json:"description"`
	InputSchema  json.RawMessage `json:"inputSchema"`
	OutputSchema json.RawMessage `json:"outputSchema"`
}

// Tools answers every tool, in the order schema/tools.yaml lists them.
func Tools() ([]Tool, error) {
	var tools []Tool
	if err := json.Unmarshal(toolsJSON, &tools); err != nil {
		return nil, fmt.Errorf("tools.json: %w", err)
	}
	return tools, nil
}

// Named answers the tool called name; it panics when there is none, since a tool the code
// registers and the schema does not describe is a build that disagrees with itself.
func Named(name string) Tool {
	tools, err := Tools()
	if err != nil {
		panic(err)
	}
	for _, tool := range tools {
		if tool.Name == name {
			return tool
		}
	}
	panic(fmt.Sprintf("no tool %q in tools.json; regenerate schemas/workbench-mcp", name))
}
