// Package cli is the part of freehand's command line (cli.py) that serves the runtime: `gohand login|logout|status|
// models|trace`. They reach the sign-in, the stored keys, the model listing and the call trace reader, which the
// headless loop does not call by itself. Each function returns the process exit code.
package cli

import (
	"bufio"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/SARTHAK2511/GoHand/internal/auth"
	"github.com/SARTHAK2511/GoHand/internal/calltrace"
	"github.com/SARTHAK2511/GoHand/internal/jsonx"
	"github.com/SARTHAK2511/GoHand/internal/loop"
	"github.com/SARTHAK2511/GoHand/internal/providers/copilot"
	"github.com/SARTHAK2511/GoHand/internal/pyx"
)

// keyServices are the API-key services of cli.py's KEY_SERVICES that name a variable.
var keyServices = map[string]string{"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}

func get(o *jsonx.Object, k string) any {
	if o == nil {
		return nil
	}
	v, _ := o.Get(k)
	return v
}

func keyName(service, keyEnv string) string {
	if keyEnv != "" {
		return keyEnv
	}
	return keyServices[service]
}

// Login is cmd_login: the ChatGPT browser sign-in, or with a service (openai, anthropic) or --key-env an API key
// read from the first line of stdin and saved in auth.json.
func Login(args []string, in io.Reader, out, errw io.Writer) int {
	fs := flag.NewFlagSet("login", flag.ContinueOnError)
	fs.SetOutput(errw)
	keyEnv := fs.String("key-env", "", "save the API key read from stdin under this variable name")
	port := fs.Int("port", auth.DefaultPort, "port of the local sign-in callback")
	noBrowser := fs.Bool("no-browser", false, "print the sign-in address instead of opening a browser")
	newAccount := fs.Bool("new-account", false, "add another ChatGPT account")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	service := fs.Arg(0)
	store := auth.NewStore("")
	if name := keyName(service, *keyEnv); name != "" {
		key, _ := bufio.NewReader(in).ReadString('\n')
		key = strings.TrimSpace(key)
		if key == "" {
			fmt.Fprintln(errw, "No key given.")
			return 1
		}
		if _, err := store.SetAPIKey(name, &key); err != nil {
			fmt.Fprintln(errw, err)
			return 1
		}
		fmt.Fprintf(out, "Saved the %s API key (only your account can read it). It is used when %s is not set in the environment.\n", name, name)
		return 0
	}
	if service != "" {
		fmt.Fprintf(errw, "unknown service %q (openai, anthropic, or --key-env NAME)\n", service)
		return 2
	}
	o := auth.DefaultOptions()
	o.Port, o.NewAccount = *port, *newAccount
	if *noBrowser {
		o.OpenBrowser = func(string) {}
	}
	acct, first, err := auth.Login(store, o)
	if err != nil {
		fmt.Fprintf(errw, "Sign-in failed: %s\n", err)
		return 1
	}
	who := get(acct, "email")
	if !pyx.Truthy(who) {
		who = get(acct, "subject")
	}
	fmt.Fprintf(out, "Signed in with ChatGPT as %s.\n", pyx.Str(who))
	if !pyx.Truthy(get(acct, "plan_usage")) {
		fmt.Fprintln(out, "Plan usage was not granted, so this sign-in cannot use your ChatGPT plan. Run `gohand login` again and allow it, or use your own API key (`gohand login openai`).")
		return 1
	}
	if first {
		fmt.Fprintf(out, "\nYou're using your ChatGPT plan\nRequests count toward your ChatGPT plan usage. You can cap the weekly share or check your usage at %s\n", auth.UsageURL)
	}
	return 0
}

// Logout is cmd_logout for the ChatGPT sign-in and for a saved key.
func Logout(args []string, out, errw io.Writer) int {
	fs := flag.NewFlagSet("logout", flag.ContinueOnError)
	fs.SetOutput(errw)
	keyEnv := fs.String("key-env", "", "remove the saved key of this variable")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	store := auth.NewStore("")
	if name := keyName(fs.Arg(0), *keyEnv); name != "" {
		removed, err := store.SetAPIKey(name, nil)
		if err != nil {
			fmt.Fprintln(errw, err)
			return 1
		}
		if removed {
			fmt.Fprintf(out, "Removed the saved %s API key.\n", name)
		} else {
			fmt.Fprintf(out, "No %s API key is saved.\n", name)
		}
		return 0
	}
	acct, err := store.Active()
	if err != nil {
		fmt.Fprintln(errw, err)
		return 1
	}
	if acct == nil || !pyx.Truthy(get(acct, "refresh_token")) {
		fmt.Fprintln(out, "Not signed in.")
		return 0
	}
	revoked, err := auth.Logout(store)
	if err != nil {
		fmt.Fprintln(errw, err)
		return 1
	}
	if revoked {
		fmt.Fprintln(out, "Signed out; the refresh token was revoked.")
	} else {
		fmt.Fprintln(out, "Signed out locally, but revocation could not be confirmed. To be sure, disconnect the app in ChatGPT Settings > Security and login > Sign in with ChatGPT.")
	}
	return 0
}

// Status is cmd_status: every credential that could be used, without showing any of them.
func Status(out io.Writer) int {
	store := auth.NewStore("")
	acct, _ := store.Active()
	signedIn := acct != nil && pyx.Truthy(get(acct, "refresh_token"))
	if signedIn {
		who := get(acct, "email")
		if !pyx.Truthy(who) {
			who = get(acct, "subject")
		}
		fmt.Fprintf(out, "Signed in with ChatGPT as %s\n", pyx.Str(who))
		if !pyx.Truthy(get(acct, "plan_usage")) {
			fmt.Fprintln(out, "Plan usage is not enabled for this sign-in; run `gohand login` again and allow it.")
		}
	} else {
		fmt.Fprintln(out, "Not signed in with ChatGPT (`gohand login`).")
	}
	saved := store.APIKeys()
	names := map[string]bool{}
	for _, n := range keyServices {
		names[n] = true
	}
	saved.Each(func(k string, _ any) bool { names[k] = true; return true })
	var sorted []string
	for n := range names {
		sorted = append(sorted, n)
	}
	sort.Strings(sorted)
	found := 0
	for _, n := range sorted {
		_, isSaved := saved.Get(n)
		switch {
		case os.Getenv(n) != "":
			fmt.Fprintf(out, "API key %s: environment\n", n)
		case isSaved:
			fmt.Fprintf(out, "API key %s: saved\n", n)
		default:
			continue
		}
		found++
	}
	if found == 0 {
		fmt.Fprintln(out, "No API keys (`gohand login openai`, `gohand login anthropic`, or the environment).")
	}
	ready := copilot.Ready()
	if ready {
		fmt.Fprintln(out, "GitHub Copilot: configured (official runtime verifies credentials when used).")
	}
	if p := auth.GoogleProblem(); p != "" {
		fmt.Fprintf(out, "Google Cloud (Vertex AI): %s\n", p)
	} else {
		fmt.Fprintln(out, "Google Cloud (Vertex AI): signed in")
	}
	if signedIn || found > 0 || ready {
		return 0
	}
	return 1
}

// Models lists the models a credential may use: the ChatGPT sign-in, or with --key-env and --api-base an API key.
func Models(args []string, out, errw io.Writer) int {
	fs := flag.NewFlagSet("models", flag.ContinueOnError)
	fs.SetOutput(errw)
	keyEnv := fs.String("key-env", "", "list with the key of this variable (with --api-base)")
	base := fs.String("api-base", "", "address of the service")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	var token string
	if *keyEnv != "" {
		token = loop.APIKey(*keyEnv)
		if token == "" {
			fmt.Fprintf(errw, "%s is not set.\n", *keyEnv)
			return 1
		}
	} else {
		t, err := auth.NewStore("").AccessToken(false, 60*time.Second)
		if err != nil {
			fmt.Fprintln(errw, err)
			return 1
		}
		token = t
	}
	models, err := auth.ListModels(token, *base, 5*time.Second)
	if err != nil {
		fmt.Fprintf(errw, "Could not list the models: %s\n", err)
		return 1
	}
	for _, m := range models {
		fmt.Fprintf(out, "%s\t%s\n", pyx.Str(m.Slug), pyx.Str(m.Name))
	}
	return 0
}

// Trace is cmd_trace for a session directory: what every model call was sent. `--request N` prints request N exactly
// as sent, `--verify` rebuilds each and checks its hash.
func Trace(args []string, out, errw io.Writer) int {
	fs := flag.NewFlagSet("trace", flag.ContinueOnError)
	fs.SetOutput(errw)
	req := fs.Int64("request", 0, "print this request as it was sent")
	verify := fs.Bool("verify", false, "check that every request rebuilds exactly as sent")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	dir := fs.Arg(0)
	if dir == "" {
		dir = loop.SessionDir()
	}
	dir, _ = filepath.Abs(dir)
	r := calltrace.NewReader(calltrace.TraceDir(dir))
	if len(r.Requests) == 0 {
		fmt.Fprintf(errw, "%s has no call trace.\n", filepath.Base(dir))
		return 1
	}
	var ns []int64
	for n := range r.Requests {
		ns = append(ns, n)
	}
	sort.Slice(ns, func(i, j int) bool { return ns[i] < ns[j] })
	switch {
	case *req != 0:
		if _, ok := r.Requests[*req]; !ok {
			fmt.Fprintf(errw, "No request %d; this session has 1 to %d.\n", *req, ns[len(ns)-1])
			return 1
		}
		fmt.Fprintln(out, jsonx.MustMarshal(r.Body(*req), jsonx.Indent1))
		return 0
	case *verify:
		var bad []string
		for _, n := range ns {
			if !r.Check(n) {
				bad = append(bad, fmt.Sprint(n))
			}
		}
		msg := fmt.Sprintf("%d of %d requests rebuild exactly as sent", len(ns)-len(bad), len(ns))
		if len(bad) > 0 {
			msg += "; these do not: " + strings.Join(bad, ", ")
		}
		fmt.Fprintln(out, msg)
		if len(bad) > 0 {
			return 1
		}
		return 0
	}
	fmt.Fprintf(out, "%s · %d requests\n", filepath.Base(dir), len(ns))
	fmt.Fprintf(out, "%4s  %4s  %5s  %4s\n", "#", "turn", "items", "new")
	for _, n := range ns {
		q := r.Requests[n]
		turn, _ := q.Rec.Get("turn")
		add, _ := q.Rec.Get("add")
		na, _ := add.([]any)
		fmt.Fprintf(out, "%4d  %4s  %5d  %4d\n", n, pyx.Str(turn), len(q.List), len(na))
	}
	fmt.Fprintln(out, "gohand trace DIR --request N prints a request exactly as sent; --verify checks them all.")
	return 0
}
