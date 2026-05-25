#!/usr/bin/env python3
"""
nc.py — CLI для работы с файлами в Nextcloud (WebDAV) и конвертации через OnlyOffice.

Конфиг читается из ../config.json (рядом со скриптом) или из переменных окружения:
  NC_URL, NC_USER, NC_PASS, OO_URL, OO_SECRET

Команды:
  nc.py ls [remote_dir]                 список файлов (по умолчанию корень)
  nc.py get <remote> <local>            скачать файл
  nc.py put <local> <remote>            загрузить/перезаписать файл (создаёт папки)
  nc.py cat <remote>                    вывести текстовый файл в stdout
  nc.py rm <remote>                     удалить файл/папку
  nc.py mkdir <remote_dir>              создать папку (рекурсивно)
  nc.py mv <src> <dst>                  переместить/переименовать
  nc.py cp <src> <dst>                  копировать
  nc.py exists <remote>                 проверить существование (exit 0/1)
  nc.py share <remote> [--password P]   создать публичную ссылку (печатает url и token)
  nc.py unshare <token>                 удалить шару по token
  nc.py convert <remote> <fmt> [--out R]  конвертировать через OnlyOffice (pdf/docx/xlsx/...)
                                          результат кладётся в --out или рядом с .<fmt>
  nc.py editlink <remote>               ссылка на файл в веб-интерфейсе (открыть в OnlyOffice)

Все remote-пути — относительно корня файлов пользователя, можно с ведущим / или без.
"""
import sys, os, json, base64, urllib.request, urllib.parse, urllib.error, time, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))


def load_cfg():
    cfg = {}
    p = os.path.join(HERE, "..", "config.json")
    if os.path.exists(p):
        cfg = json.load(open(p, encoding="utf-8"))
    return {
        "url": os.environ.get("NC_URL", cfg.get("nextcloud_url", "")).rstrip("/"),
        "user": os.environ.get("NC_USER", cfg.get("user", "")),
        "pw": os.environ.get("NC_PASS", cfg.get("app_password", "")),
        "oo_url": os.environ.get("OO_URL", cfg.get("onlyoffice_url", "")).rstrip("/"),
        "oo_secret": os.environ.get("OO_SECRET", cfg.get("onlyoffice_jwt_secret", "")),
    }


CFG = load_cfg()


def _auth():
    return "Basic " + base64.b64encode(f"{CFG['user']}:{CFG['pw']}".encode()).decode()


def _dav_url(remote):
    remote = remote.lstrip("/")
    quoted = urllib.parse.quote(remote)
    return f"{CFG['url']}/remote.php/dav/files/{CFG['user']}/{quoted}"


def _req(url, method="GET", data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", _auth())
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers or {})


def cmd_ls(args):
    remote = args[0] if args else ""
    body = (
        '<?xml version="1.0"?><d:propfind xmlns:d="DAV:">'
        '<d:prop><d:getcontentlength/><d:getlastmodified/><d:resourcetype/></d:prop>'
        "</d:propfind>"
    )
    url = _dav_url(remote)
    if not url.endswith("/"):
        url += "/"
    st, data, _ = _req(url, "PROPFIND", body.encode(),
                        {"Depth": "1", "Content-Type": "application/xml"})
    if st >= 300:
        sys.exit(f"PROPFIND {st}: {data.decode(errors='replace')[:300]}")
    import re
    text = data.decode("utf-8", "replace")
    base = f"/remote.php/dav/files/{CFG['user']}/"
    entries = re.findall(r"<d:response>(.*?)</d:response>", text, re.S)
    rows = []
    for e in entries:
        href = re.search(r"<d:href>(.*?)</d:href>", e)
        if not href:
            continue
        path = urllib.parse.unquote(href.group(1))
        if not path.startswith(base):
            continue
        rel = path[len(base):]
        if rel.rstrip("/") == remote.strip("/"):
            continue  # сама папка
        is_dir = "<d:collection" in e
        size = re.search(r"<d:getcontentlength>(\d+)</d:getcontentlength>", e)
        sz = "<dir>" if is_dir else (size.group(1) if size else "?")
        rows.append((rel, sz))
    for rel, sz in sorted(rows):
        print(f"{sz:>10}  {rel}")


def cmd_get(args):
    remote, local = args[0], args[1]
    st, data, _ = _req(_dav_url(remote))
    if st >= 300:
        sys.exit(f"GET {st}: {data.decode(errors='replace')[:300]}")
    open(local, "wb").write(data)
    print(f"saved {len(data)} bytes -> {local}")


def cmd_cat(args):
    st, data, _ = _req(_dav_url(args[0]))
    if st >= 300:
        sys.exit(f"GET {st}")
    sys.stdout.write(data.decode("utf-8", "replace"))


def _mkcol_parents(remote):
    parts = remote.strip("/").split("/")[:-1]
    cur = ""
    for p in parts:
        cur = (cur + "/" + p).strip("/")
        _req(_dav_url(cur), "MKCOL")


def cmd_put(args):
    local, remote = args[0], args[1]
    _mkcol_parents(remote)
    data = open(local, "rb").read()
    st, resp, _ = _req(_dav_url(remote), "PUT", data,
                       {"Content-Type": "application/octet-stream"})
    if st >= 300:
        sys.exit(f"PUT {st}: {resp.decode(errors='replace')[:300]}")
    print(f"uploaded {len(data)} bytes -> {remote} (http {st})")


def cmd_rm(args):
    st, resp, _ = _req(_dav_url(args[0]), "DELETE")
    if st >= 300:
        sys.exit(f"DELETE {st}: {resp.decode(errors='replace')[:200]}")
    print(f"deleted {args[0]} (http {st})")


def cmd_mkdir(args):
    remote = args[0]
    parts = remote.strip("/").split("/")
    cur = ""
    for p in parts:
        cur = (cur + "/" + p).strip("/")
        _req(_dav_url(cur), "MKCOL")
    print(f"mkdir -p {remote}")


def cmd_mv(args):
    src, dst = args[0], args[1]
    st, resp, _ = _req(_dav_url(src), "MOVE", headers={"Destination": _dav_url(dst)})
    if st >= 300:
        sys.exit(f"MOVE {st}: {resp.decode(errors='replace')[:200]}")
    print(f"moved {src} -> {dst} (http {st})")


def cmd_cp(args):
    src, dst = args[0], args[1]
    st, resp, _ = _req(_dav_url(src), "COPY", headers={"Destination": _dav_url(dst)})
    if st >= 300:
        sys.exit(f"COPY {st}: {resp.decode(errors='replace')[:200]}")
    print(f"copied {src} -> {dst} (http {st})")


def cmd_exists(args):
    st, _, _ = _req(_dav_url(args[0]), "HEAD")
    print("yes" if st < 300 else "no")
    sys.exit(0 if st < 300 else 1)


def _ocs(method, path, params):
    url = f"{CFG['url']}/ocs/v2.php/{path}?format=json"
    data = urllib.parse.urlencode(params).encode() if params else None
    st, body, _ = _req(url, method, data, {"OCS-APIRequest": "true"})
    return st, json.loads(body.decode("utf-8", "replace"))


def cmd_share(args):
    remote = args[0]
    pw = None
    if "--password" in args:
        pw = args[args.index("--password") + 1]
    params = {"path": "/" + remote.lstrip("/"), "shareType": 3, "permissions": 1}
    if pw:
        params["password"] = pw
    st, j = _ocs("POST", "apps/files_sharing/api/v1/shares", params)
    d = j.get("ocs", {}).get("data", {})
    if not d.get("token"):
        sys.exit(f"share failed: {json.dumps(j)[:300]}")
    print("token:", d["token"])
    print("url:", d.get("url"))
    print("download:", f"{CFG['url']}/s/{d['token']}/download")


def cmd_unshare(args):
    token = args[0]
    # найти share id по token
    st, j = _ocs("GET", "apps/files_sharing/api/v1/shares", None)
    for s in j.get("ocs", {}).get("data", []):
        if s.get("token") == token:
            _ocs("DELETE", f"apps/files_sharing/api/v1/shares/{s['id']}", None)
            print("unshared", token)
            return
    print("token not found")


def cmd_editlink(args):
    # ссылка на файл в веб-UI; открывается в OnlyOffice
    remote = "/" + args[0].lstrip("/")
    print(f"{CFG['url']}/apps/files/?dir=" +
          urllib.parse.quote(os.path.dirname(remote) or "/"))
    print("(открой файл в этой папке — он откроется в OnlyOffice)")


def cmd_convert(args):
    import jwt
    remote = args[0]
    out_fmt = args[1]
    out_remote = None
    if "--out" in args:
        out_remote = args[args.index("--out") + 1]
    if not out_remote:
        base = remote.rsplit(".", 1)[0]
        out_remote = f"{base}.{out_fmt}"
    in_fmt = remote.rsplit(".", 1)[-1].lower()

    # временная публичная ссылка (OnlyOffice не принимает basic-auth в URL)
    params = {"path": "/" + remote.lstrip("/"), "shareType": 3, "permissions": 1}
    st, j = _ocs("POST", "apps/files_sharing/api/v1/shares", params)
    d = j.get("ocs", {}).get("data", {})
    token = d.get("token")
    if not token:
        sys.exit(f"share failed: {json.dumps(j)[:300]}")
    share_dl = f"{CFG['url']}/s/{token}/download"
    try:
        body = {
            "async": False, "filetype": in_fmt, "outputtype": out_fmt,
            "key": "k" + hashlib.md5(f"{remote}{time.time()}".encode()).hexdigest()[:16],
            "title": os.path.basename(remote), "url": share_dl,
        }
        body["token"] = jwt.encode(body, CFG["oo_secret"], algorithm="HS256")
        req = urllib.request.Request(
            f"{CFG['oo_url']}/ConvertService.ashx",
            data=json.dumps(body).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json")
        req.add_header("Authorization", "Bearer " +
                       jwt.encode({"payload": body}, CFG["oo_secret"], algorithm="HS256"))
        resp = json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
        if "error" in resp:
            sys.exit(f"OnlyOffice convert error: {resp['error']}")
        file_url = resp["fileUrl"]
        # docserver отдаёт по внутреннему/внешнему url; скачиваем
        converted = urllib.request.urlopen(file_url, timeout=120).read()
    finally:
        # удаляем временную шару
        st2, j2 = _ocs("GET", "apps/files_sharing/api/v1/shares", None)
        for s in j2.get("ocs", {}).get("data", []):
            if s.get("token") == token:
                _ocs("DELETE", f"apps/files_sharing/api/v1/shares/{s['id']}", None)
    # заливаем результат
    _mkcol_parents(out_remote)
    st3, r3, _ = _req(_dav_url(out_remote), "PUT", converted,
                      {"Content-Type": "application/octet-stream"})
    if st3 >= 300:
        sys.exit(f"PUT result {st3}")
    print(f"converted {remote} -> {out_remote} ({len(converted)} bytes)")


CMDS = {
    "ls": cmd_ls, "get": cmd_get, "put": cmd_put, "cat": cmd_cat, "rm": cmd_rm,
    "mkdir": cmd_mkdir, "mv": cmd_mv, "cp": cmd_cp, "exists": cmd_exists,
    "share": cmd_share, "unshare": cmd_unshare, "convert": cmd_convert,
    "editlink": cmd_editlink,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(1)
    if not CFG["url"] or not CFG["pw"]:
        sys.exit("config.json не заполнен (nextcloud_url / app_password)")
    CMDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
