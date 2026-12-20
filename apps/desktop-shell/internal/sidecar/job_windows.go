package sidecar

import (
	"os/exec"
	"unsafe"

	"golang.org/x/sys/windows"
)

// StartInJob starts command inside a job object that kills it, and whatever it starts (but the
// editors it opens, which leave the job on purpose), when this process goes: a window that is
// killed never leaves a server behind. The job's handle stays open
// for as long as this process lives. The server is put in the job the moment it has started,
// before it has imported enough to start anything of its own.
func StartInJob(command *exec.Cmd) error {
	if err := command.Start(); err != nil {
		return err
	}
	job, err := killOnCloseJob()
	if err != nil {
		return nil // still running, only not tied to the window: as good as it gets
	}
	process, err := windows.OpenProcess(windows.PROCESS_SET_QUOTA|windows.PROCESS_TERMINATE, false,
		uint32(command.Process.Pid))
	if err != nil {
		return nil
	}
	defer windows.CloseHandle(process)
	_ = windows.AssignProcessToJobObject(job, process)
	return nil
}

func killOnCloseJob() (windows.Handle, error) {
	job, err := windows.CreateJobObject(nil, nil)
	if err != nil {
		return 0, err
	}
	limits := windows.JOBOBJECT_EXTENDED_LIMIT_INFORMATION{}
	// BREAKAWAY_OK: a program the server opens an image in (Krita, Aseprite) asks to leave the
	// job, so quitting the app never kills an editor holding unsaved work. Nothing else asks.
	limits.BasicLimitInformation.LimitFlags = windows.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE |
		windows.JOB_OBJECT_LIMIT_BREAKAWAY_OK
	_, err = windows.SetInformationJobObject(job, windows.JobObjectExtendedLimitInformation,
		uintptr(unsafe.Pointer(&limits)), uint32(unsafe.Sizeof(limits)))
	if err != nil {
		windows.CloseHandle(job)
		return 0, err
	}
	return job, nil
}

// Stop kills the server (Python; the job ends what it started when the window goes). It does not
// wait: exited is for the forms that ask first.
func Stop(command *exec.Cmd, _ <-chan struct{}) {
	if command.Process != nil {
		_ = command.Process.Kill()
	}
}

// EndAll does nothing: the job kills what is left of the server as the window's process ends.
func EndAll(*exec.Cmd) {}
