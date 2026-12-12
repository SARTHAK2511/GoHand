package loop

import (
	"github.com/SARTHAK2511/GoHand/internal/jsonx"
	"github.com/SARTHAK2511/GoHand/internal/providers/chat"
	"github.com/SARTHAK2511/GoHand/internal/pyx"
)

// AnthropicToResponses is providers.to_responses(): a Messages API transcript as Responses items. Thinking blocks
// only verify for the model that wrote them, so they are left out; an image inside a tool result follows the
// output as a user message.
func AnthropicToResponses(items []any) []any {
	out := []any{}
	for _, x := range items {
		it, _ := x.(*jsonx.Object)
		role, c := get(it, "role"), get(it, "content")
		if role == "system" {
			out = append(out, obj("type", "message", "role", "developer",
				"content", []any{obj("type", "input_text", "text", chat.Plain(c))}))
			continue
		}
		var blocks []any
		if s, ok := c.(string); ok {
			blocks = []any{obj("type", "text", "text", s)}
		} else if truthy(c) {
			l, _ := c.([]any)
			for _, b := range l {
				if bo, ok := b.(*jsonx.Object); ok {
					blocks = append(blocks, bo)
				}
			}
		}
		switch role {
		case "assistant":
			var texts []any
			for _, b := range blocks {
				bo := b.(*jsonx.Object)
				switch {
				case get(bo, "type") == "text" && truthy(get(bo, "text")):
					texts = append(texts, obj("type", "output_text", "text", get(bo, "text")))
				case get(bo, "type") == "tool_use":
					if len(texts) > 0 {
						out = append(out, obj("type", "message", "role", "assistant", "content", texts))
						texts = nil
					}
					var in any = jsonx.NewObject()
					if v := get(bo, "input"); truthy(v) {
						in = v
					}
					out = append(out, obj("type", "function_call", "call_id", get(bo, "id"), "name", get(bo, "name"),
						"arguments", dumpsASCII(in)))
				}
			}
			if len(texts) > 0 {
				out = append(out, obj("type", "message", "role", "assistant", "content", texts))
			}
		case "user":
			var parts []any
			for _, b := range blocks {
				bo := b.(*jsonx.Object)
				if get(bo, "type") == "tool_result" {
					rc := get(bo, "content")
					var sub []any
					var text string
					if l, ok := rc.([]any); ok {
						sub = chat.ResponsesParts(l)
						text = chat.Plain(rc)
					} else if truthy(rc) {
						text = pyx.Str(rc)
					}
					out = append(out, obj("type", "function_call_output", "call_id", get(bo, "tool_use_id"), "output", text))
					var images []any
					for _, p := range sub {
						if get(p.(*jsonx.Object), "type") == "input_image" {
							images = append(images, p)
						}
					}
					if len(images) > 0 {
						out = append(out, obj("type", "message", "role", "user", "content", images))
					}
				} else {
					parts = append(parts, chat.ResponsesParts([]any{b})...)
				}
			}
			if len(parts) > 0 {
				out = append(out, obj("type", "message", "role", "user", "content", parts))
			}
		}
	}
	return out
}
