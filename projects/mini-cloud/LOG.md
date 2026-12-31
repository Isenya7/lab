# mini-cloud: build log

Real open-source versions of cloud services on my homelab, controlled with real AWS tools where possible.

**Sanitized:** IPs, usernames, hostnames, account names, passwords and keys are replaced with placeholders:
`<homelab-ip>`, `<user>`, `<homelab>`, `<access-key>`, `<secret-key>`

---

## 2026-12-19
- SSH'd into the homelab: `ssh <user>@<homelab-ip>`
- `docker ps` to see whats already running. docker works, 12 containers all up 11 days + healthy
  - nextcloud all-in-one (apache, nextcloud, postgres, redis, collabora, imaginary, notify-push, mastercontainer)
  - immich (server, postgres, machine learning, valkey)
  - ports already taken on the host: 8080, 11000, 2283. the other ports (9000, 5432, 6379...) are only inside docker, not on the host, so theyre not taken
  - note to self: i set all this up before but claude wrote every command, i was just hands. this time i wanna actually get what each command does
- learned: `"9000:9000"` = laptop port : container port. left side i pick (any free port), right side is whatever the app listens on

## 2026-12-20
- 00:32 back after slacking off
- learned: `./data:/data` = laptop folder : container folder, basically the same folder seen from 2 places. image = master copy, container = throwaway copy, volume = the part u keep when the container dies
- learned: a compose file is just a `docker run` command written in a file (`ports` = -p, `volumes` = -v), then `docker compose up -d`
- 01:17 made the folder: `mkdir -p ~/mini-cloud/minio` then `cd` into it
- started `compose.yml`: services > minio > image + ports. indent matters (2 spaces, no tabs)
- minio has 2 things built in: storage api on 9000 (where `aws s3` cmds go) + a console website on 9001 (like the aws management console, NOT cloudtrail, cloudtrail = activity log). so 2 port lines: `9000:9000` + `9001:9001`
- lesson: u cant guess ports/folders/settings, u look them up in the image's docs. check those 3 things before writing any compose file
- 01:27 PLOT TWIST: checked the docs before running anything. minio's github got archived (apr 2026, "no longer maintained") and they stopped publishing ready-made docker images for the free version. the docker hub page 404s. so `image: minio/minio` is dead/outdated
- 01:29 renamed the folder so it's not tied to minio: `mv minio s3` (mv = move, moving to a new name = rename). kept compose.yml, most of it carries over
- 01:33 picked **rustfs** (built as a minio replacement, has a console, 1 container, very active). read their `docker-compose-simple.yml` on github myself and found the 3 things:
  - image: `rustfs/rustfs:latest`
  - ports: 9000 (s3 api) + 9001 (console), same as minio. `${RUSTFS_S3_PORT:-9000}` = use that variable if its set, otherwise 9000
  - volumes: `/data` (files) + `/logs` inside the container
- wrote the whole compose.yml myself: image rustfs, ports 9000+9001, volume `./data:/data`, environment = access key + secret key (aws words for username + password) pulled from a hidden `.env` file so the password never goes in the compose file or github
- learned: build = make an image from a Dockerfile, compose = run containers from compose.yml. rustfs image is premade (pulled from docker hub), most docker stuff is premade, the real work is picking + wiring + securing it
- 01:43 `docker compose up -d` → pulled the image (~2 min), created network `s3_default`, container `s3-rustfs-1` STARTED
- **next time:** `docker compose ps` + `docker compose logs` to check it's healthy (watch for permission errors on ./data), then open the console in a browser at `http://<homelab-ip>:9001`, then install the aws cli and run `aws s3` commands against it
- (old note) next time: pick a different s3-compatible storage that's still maintained (look up: garage, seaweedfs, rustfs), check its docs for ports/folders/settings, then swap it into compose.yml

## 2026-12-20 (evening): first real bug
- 17:25 `docker compose ps` showed NOTHING. ps only shows running containers, `ps -a` shows stopped ones too → `Exited (1) 16 hours ago`. exit 0 = fine, anything else = crashed
- `docker compose logs` → `[FATAL] Server runtime failed: File access denied`. the answer is usually in the last lines of the logs
- `ls -ln` (n = owners as numbers): `data/` owned by `0 0` = root. compose.yml is `1000 1000` = me
- why root? i never made `data/`, docker did. on `up` it saw `./data` didnt exist and created it, and docker runs as root. proof: compose.yml 06:38, data/ 06:43 (the exact moment i ran up)
- who does rustfs run as? asked the image: `docker run --rm --entrypoint id rustfs/rustfs:latest` → `uid=10001(rustfs)`. (--rm = throwaway, --entrypoint id = run `id` instead of rustfs)
- 18:20 fix: `sudo chown -R 10001:10001 data` (change owner to rustfs, -R = everything inside too), then `docker compose up -d` → **Up**, ports 9000-9001 mapped
- lesson: make the folder yourself before `up` (`mkdir data`) + chown it to the container's user. thats literally what rustfs's official "permission helper" container does
- **next:** open the console at `http://<homelab-ip>:9001`, then aws cli
- console wouldnt load. checked one layer at a time: `curl -I http://localhost:9001` on the homelab → `501` but `server: RustFS`, so the server's alive (it just doesnt do header-only requests). `sudo ufw status` → inactive, so not the firewall
- 20:39 fix: the console isnt at the root, its at `http://<homelab-ip>:9001/rustfs/console/`. (root gives 403). console is UP
- **next:** make a bucket + upload a file in the console, then do the same with the aws cli
- learned: chown = WHO owns it, chmod = WHAT they can do (r4 w2 x1). `mkdir data` alone wouldnt have avoided the crash, the chown is what matters. 10001 was picked by whoever built the rustfs image
- 21:16 made `test-bucket` in the console + uploaded a gif. FIRST FILE IN MY OWN S3
- `sudo ls -R data/test-bucket` → the gif shows up as a FOLDER with `xl.meta` inside. rustfs stores objects its own way, so go through s3 to get files, not the raw folder
- **next:** delete the container + bring it back, see if the gif survives. then aws cli
- 21:18 deleted the container (`docker compose down`) + made a new one (`up -d`) → gif still there. container = throwaway, `./data` lives on the homelab's disk
- installed the aws cli on my pc, NOT the homelab. pc = client (sends requests), homelab = server (rustfs answers). first on windows, then wsl using the one-line install script i found in the aws docs
- `aws configure --profile homelab` = save a login. access key = username, secret key = password, homelab = just a nickname
- 23:16 `aws s3 ls --profile homelab --endpoint-url http://<homelab-ip>:9000` → `test-bucket`. REAL AWS TOOL, MY OWN SERVER. errors on the way:
  - no `--profile` → "unable to locate credentials" (doesnt know who i am)
  - no `--endpoint-url` → "access key does not exist in our records" (it went to the real amazon lol)
- **next:** upload a file with `aws s3 cp`, then maybe a nightly backup with `aws s3 sync`

## 2026-12-21: first upload from the terminal
- saved the endpoint in my profile so i dont type it every time: `aws configure set endpoint_url http://<homelab-ip>:9000 --profile homelab`
- 13:21 uploaded `~/test.txt` into `test-bucket` with `aws s3 cp <what> <where> --profile homelab`. where = `s3://bucket-name/`
- `aws s3 ls` = list buckets, `aws s3 ls s3://test-bucket/` = look inside one → gif + test.txt (15 bytes) both there
- **next:** back up a real folder with `aws s3 sync`
- 14:50 backed up a real folder (my aws flashcards, ~14 MB) with `aws s3 sync "<folder path>" s3://test-bucket/flashcards/ --profile homelab`. quotes bc the path has a space in it (thx bandit)
- didnt have to make `flashcards/` first. s3 has no real folders, its just the start of the file's name (a prefix)
- cp = one file, sync = whole folder but only whats new or changed
- 15:02 ran the same sync again → nothing uploaded. added 1 file (`synctest.txt`), ran it again → only that 1 file went up. so i can run it every day and it only sends whats new
- 15:05 put the sync in a script (`~/backup.sh`, line 1 = `#!/bin/bash`). wouldnt run: "exists but is not an executable file" → `ls -la` showed `-rw-r--r--`, no x
- fixed it myself: `chmod 7` was wrong (`-------rwx`, thats 007 = everyone else gets everything and i get nothing). `chmod 744` = me rwx, everyone else read only. works
- **next:** make it run by itself with cron
- 16:25 CRON WORKS. my pc backs itself up now. `*/5 * * * * ~/backup.sh >> ~/backup.log 2>&1` = every 5 min, and save the output + errors to a log
  - 5 slots: minute hour day month weekday. forgot the minute one at first
  - cron has a short PATH so it might not find `aws`. used the full path (`which aws`) in the script. PATH = the list of folders the terminal looks in for commands
  - `>>` = add to the end of a file, `2>&1` = put errors in there too
  - test: made `crontest.txt`, didnt touch anything, the log said `upload: ...crontest.txt`
- **next:** turn on versioning, wreck a file on purpose, bring the old one back
- 18:45 added `date` to the script so every run says when it happened. `;` = run this, then that
- deleted a file from the bucket → next run put it back. my pc is the real copy, the bucket just copies it. (deleting on my pc does NOT delete the backup unless `--delete`, which is risky without versioning)
- the log had weird blank lines from aws's progress bar. `--no-progress` fixed it. cleared the log with `> ~/backup.log`
- 22:07 turned on versioning: `aws s3api put-bucket-versioning --bucket test-bucket --versioning-configuration Status=Enabled`. check with `get-bucket-versioning` → "Enabled". (s3api = the detailed version of s3, for settings)
- wrecked `synctest.txt` on purpose, ran `~/backup.sh` → the bad version got uploaded
- `list-object-versions` showed 2 versions: the bad one (5 bytes, IsLatest true) + the old one (10 bytes). old one has VersionId "null" bc it was uploaded before versioning was on
- got the old one back: `aws s3api get-object --bucket test-bucket --key flashcards/synctest.txt --version-id null restored.txt` → `sync test`. backup survives a mistake now
- mini-cloud scoreboard: 2 of 6 (s3 backups, versioning). next: IAM (separate logins with limited access)

## 2026-12-30: IAM (a login that can only read)
- made a second user `reader` in the rustfs console with no policy, set up `aws configure --profile reader`
- `aws s3 ls --profile reader` → AccessDenied. it knew who i was (authentication ok) but i wasnt allowed anything (authorization). no policy = denied by default
- made a policy `read-test-bucket`: `s3:ListBucket` on `arn:aws:s3:::test-bucket` (the box) + `s3:GetObject` on `arn:aws:s3:::test-bucket/*` (whats inside the box)
- still denied. the policy wasnt attached to `reader`. a policy does nothing until its attached
- download worked: `aws s3 cp s3://test-bucket/flashcards/synctest.txt $HOME/reader-test.txt --profile reader`
- upload got blocked, AccessDenied on PutObject, bc the policy only allows list + get. thats what i wanted (least privilege)
- 404 = the file isnt there, 403 / AccessDenied = not allowed
- mini-cloud scoreboard: 3 of 6 (s3 backups, versioning, IAM)
