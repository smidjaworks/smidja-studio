//go:build !windows

package home

// userFolderVariable names the user's own folder, as os.UserHomeDir reads it on Linux and macOS.
const userFolderVariable = "HOME"
