package responses

import (
	"bufio"
	"bytes"
	"context"
	"fmt"
	"io"
	"net"
	"net/http"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/SARTHAK2511/GoHand/internal/jsonx"
	"github.com/SARTHAK2511/GoHand/internal/providers/common"
)

func fmtG(f float64) string { return strconv.FormatFloat(f, 'g', -1, 64) }

// timeoutConn applies the socket timeout to every operation (Python's per-call settimeout).
type timeoutConn struct {
	net.Conn
	d time.Duration
}

func (c *timeoutConn) Read(b []byte) (int, error) {
	c.Conn.SetReadDeadline(time.Now().Add(c.d))
	return c.Conn.Read(b)
}
func (c *timeoutConn) Write(b []byte) (int, error) {
	c.Conn.SetWriteDeadline(time.Now().Add(c.d))
	return c.Conn.Write(b)
}

func newClient(tr *SocketTracker, timeout time.Duration) *http.Client {
	d := &net.Dialer{Timeout: timeout}
	t := &http.Transport{
		Proxy:             common.ProxyFromEnv,
		DisableKeepAlives: true,
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			c, err := d.DialContext(ctx, network, addr)
			if err != nil {
				return nil, err
			}
			tc := &timeoutConn{Conn: c, d: timeout}
			if err := tr.Track(tc); err != nil {
				return nil, err
			}
			return tc, nil
		},
		TLSHandshakeTimeout: timeout,
	}
	return &http.Client{Transport: t, CheckRedirect: func(r *http.Request, via []*http.Request) error {
		// urllib follows 301/302/303 (a POST becomes a GET) up to 10 times and raises HTTPError for 307/308.
		if code := r.Response.StatusCode; code == 307 || code == 308 || len(via) > 10 {
			return http.ErrUseLastResponse
		}
		return nil
	}}
}

// post POSTs a JSON body; reads a stream when one was asked for, else JSON. read gets the (stall-watched) lines.
func post(a Agent, url string, headers [][2]string, body *jsonx.Object, read func(common.LineIter) (*jsonx.Object, error)) (any, error) {
	payload, err := jsonx.Dumps(body)
	if err != nil {
		return nil, err
	}
	timeout, err := common.ResponseTimeout(a.Cfg())
	if err != nil {
		return nil, err
	}
	stall, err := common.StallTimeout(a.Cfg())
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequest("POST", url, bytes.NewReader([]byte(payload)))
	if err != nil {
		return nil, err
	}
	for _, h := range headers {
		req.Header.Set(h[0], h[1])
	}
	if req.Header.Get("User-Agent") == "" {
		req.Header.Set("User-Agent", a.UserAgent())
	}
	req.Header.Set("Accept-Encoding", "identity")
	req.Close = true
	tracker := newTracker(a)
	defer tracker.release()
	resp, err := newClient(tracker, secs(timeout)).Do(req)
	if err != nil {
		return nil, unwrapURLErr(err)
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		b, _ := io.ReadAll(resp.Body)
		return nil, &common.HTTPStatusError{Status: resp.StatusCode, Body: common.DecodeReplace(b), RetryAfter: common.RetryAfterHeader(resp.Header)}
	}
	a.SetResponseStarted(true)
	a.SetResp(resp.Body)
	defer a.SetResp(nil)
	ctype := resp.Header.Get("Content-Type")
	if strings.Contains(ctype, "event-stream") || (common.Truthy(common.Get(body, "stream")) && !strings.Contains(ctype, "json")) {
		watch := newStallWatch(tracker, stall).Start()
		br := bufio.NewReaderSize(resp.Body, 65536)
		next := func() ([]byte, error) {
			line, err := br.ReadBytes('\n')
			if len(line) > 0 {
				return line, nil
			}
			return nil, err
		}
		out, err := read(watch.Lines(next))
		if err != nil {
			if sf, ok := err.(*common.StreamFailure); ok && sf.RetryAfter == nil {
				sf.RetryAfter = common.RetryAfterHeader(resp.Header)
			}
		}
		if err = watch.Finish(err); err != nil {
			return nil, err
		}
		return out, nil
	}
	b, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}
	if !utf8.Valid(b) {
		return nil, fmt.Errorf("UnicodeDecodeError: invalid utf-8 in the reply")
	}
	v, err := jsonx.Unmarshal(string(b))
	if err != nil {
		return nil, jsonx.PyDecodeError(err, string(b))
	}
	return v, nil
}

func unwrapURLErr(err error) error {
	if ue, ok := err.(interface{ Unwrap() error }); ok && ue.Unwrap() != nil {
		return ue.Unwrap()
	}
	return err
}
