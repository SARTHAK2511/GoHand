`/app/config.json` lists services. Edit it in place (keep it valid JSON, 2-space indent, `services` order unchanged,
keys within each service in the order they already have) according to these rules:

1. Every service with `"enabled": true` and `replicas` below 2 gets `replicas` set to 2.
2. In every service the key `timeout` (seconds) is renamed to `timeout_ms` and its value converted to milliseconds
   (keep its position among the keys).
3. Add a top-level key `"version": 2` after `services`.

Then write `/app/report.txt`, one line per service in the original order, in the format
`<name>: <enabled|disabled> replicas=<final replicas> timeout_ms=<value>`, followed by a final line
`total_replicas_enabled=<sum of final replicas over enabled services>`. End the file with a newline.
