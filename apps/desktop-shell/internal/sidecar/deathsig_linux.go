package sidecar

import "syscall"

// deathSignal has the kernel kill the server when the thread that started it ends (StartInJob
// keeps that thread for the life of this process, so: when the window's process ends).
func deathSignal(attributes *syscall.SysProcAttr) {
	attributes.Pdeathsig = syscall.SIGKILL
}
