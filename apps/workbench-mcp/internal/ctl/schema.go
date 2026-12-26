package ctl

import (
	"bytes"
	"encoding/json"
	"fmt"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// property is one argument, as much of its JSON Schema as a flag and its help need.
type property struct {
	Type        string    `json:"type"`
	Description string    `json:"description"`
	Enum        []any     `json:"enum"`
	Items       *property `json:"items"`
}

// schema is what a tool takes, or answers.
type schema struct {
	Properties map[string]property
	Required   []string
	order      []string // the arguments as the schema lists them
}

func (s schema) has(name string) bool {
	_, isThere := s.Properties[name]
	return isThere
}

// UnmarshalJSON reads the schema and the order its arguments are listed in.
func (s *schema) UnmarshalJSON(data []byte) error {
	var read struct {
		Properties json.RawMessage `json:"properties"`
		Required   []string        `json:"required"`
	}
	if err := json.Unmarshal(data, &read); err != nil {
		return err
	}
	s.Required = read.Required
	if len(read.Properties) == 0 {
		return nil
	}
	if err := json.Unmarshal(read.Properties, &s.Properties); err != nil {
		return err
	}
	keys := json.NewDecoder(bytes.NewReader(read.Properties))
	keys.Token() // the object's {
	for keys.More() {
		key, err := keys.Token()
		if err != nil {
			return err
		}
		s.order = append(s.order, key.(string))
		var skipped json.RawMessage
		if err := keys.Decode(&skipped); err != nil {
			return err
		}
	}
	return nil
}

func schemaOf(tool agenttools.Tool) (schema, error) {
	var takes schema
	if err := json.Unmarshal(tool.InputSchema, &takes); err != nil {
		return takes, fmt.Errorf("the workbench describes %s in a way this smidjactl cannot read: %w", commandOf(tool.Name), err)
	}
	return takes, nil
}
