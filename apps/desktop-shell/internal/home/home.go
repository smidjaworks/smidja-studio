// Package home finds the workbench's home folder the way the server's settings.home() does:
// ASSET_WORKBENCH_HOME when set, else .asset-workbench in the user's own folder.
package home

import "path/filepath"

// Folder is the home, read from the environment through getenv (os.Getenv outside tests). The
// user's own folder is read as os.UserHomeDir reads it (userFolderVariable, per system).
func Folder(getenv func(string) string) string {
	if set := getenv("ASSET_WORKBENCH_HOME"); set != "" {
		return set
	}
	return filepath.Join(getenv(userFolderVariable), ".asset-workbench")
}
