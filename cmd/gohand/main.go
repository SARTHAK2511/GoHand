// Command gohand is the Go port of Freehand's runtime (python3 src/agent.py): configured only by
// $FREEHAND_SESSION, the session directory (see internal/loop and docs/design.md).
package main

import (
	"os"

	"github.com/SARTHAK2511/GoHand/internal/loop"
)

func main() {
	// `gohand drive <plan.json>` runs the interactive Agent entry points from a plan (see internal/loop/drive.go);
	// without arguments it is the headless runtime, `python3 src/agent.py`.
	if len(os.Args) == 3 && os.Args[1] == "drive" {
		os.Exit(loop.Drive(os.Args[2]))
	}
	os.Exit(loop.Main())
}
