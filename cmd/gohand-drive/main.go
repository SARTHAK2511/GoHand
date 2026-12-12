// Command gohand-drive is the parity harness's interface to the agent: gohand with an "interface" that someone types
// into. The headless runtime never sets Agent.Steerable, so mid-turn steering (WebSocket mode of the Responses API)
// can only be exercised by something that does, as Freehand's terminal and web interfaces do. parity/diff/drivers/
// py_drive.py is the same driver for the Python runtime; both read $FH_DRIVE:
//
//	{"steerable": true, "messages": [{"text": "...", "delay": 0.3}, ...]}
//
// One goroutine sends each message in order: it waits until a steerable call is running, sleeps `delay` seconds,
// then steers the running call with the text (like Agent.queue_message while a response streams).
package main

import (
	"encoding/json"
	"os"
	"time"

	"github.com/SARTHAK2511/GoHand/internal/loop"
)

type message struct {
	Text  string  `json:"text"`
	Delay float64 `json:"delay"`
}

type driver struct {
	Steerable bool      `json:"steerable"`
	Messages  []message `json:"messages"`
}

func main() {
	var d driver
	if raw := os.Getenv("FH_DRIVE"); raw != "" {
		if err := json.Unmarshal([]byte(raw), &d); err != nil {
			os.Stderr.WriteString("gohand-drive: bad FH_DRIVE: " + err.Error() + "\n")
			os.Exit(2)
		}
	}
	os.Exit(loop.MainWith(func(a *loop.Agent) {
		a.Steerable = d.Steerable
		go func() {
			for _, m := range d.Messages {
				for !a.SteerReady() {
					time.Sleep(2 * time.Millisecond)
				}
				time.Sleep(time.Duration(m.Delay * float64(time.Second)))
				a.SteerLive(m.Text)
			}
		}()
	}))
}
