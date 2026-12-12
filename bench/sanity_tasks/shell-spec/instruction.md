Two jobs, using shell tools.

1. Create this tree under `/app/site` with exactly these modes and contents:
   - `/app/site/` directory, mode 755
   - `/app/site/bin/` directory, mode 755
   - `/app/site/bin/run.sh`, mode 750, content exactly the two lines `#!/bin/sh` and `echo ready`
   - `/app/site/conf/` directory, mode 700
   - `/app/site/conf/app.conf`, mode 640, content exactly the single line `port=8080`
   - `/app/site/logs/` directory, mode 770 (leave it empty)
   Every file ends with a trailing newline.

2. `/app/access.log` is a web server access log (common log format: the first field is the client IP, the request
   is in quotes as `"METHOD PATH HTTP/x"`, the status code follows the quoted request). Write `/app/out.txt` with
   exactly four lines, in this order:

       total_requests=<number of log lines>
       errors_5xx=<number of requests whose status is 500 to 599>
       unique_ips=<number of distinct client IPs>
       top_path=<the request path that appears most often>
