//go:build !windows

package sidecar

import "os/exec"

// StartInJob only starts command: on Windows a job ties the server to the window. Linux support
// comes later (docs/adr/0010); until then a server here outlives a window that is killed.
func StartInJob(command *exec.Cmd) error {
	return command.Start()
}
