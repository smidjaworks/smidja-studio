//go:build !windows

package sidecar

import "os/exec"

// StartInJob only starts command: the window is built for Windows, where the job ties the server
// to it. Elsewhere this is here so the package's tests build.
func StartInJob(command *exec.Cmd) error {
	return command.Start()
}
