# C5 Oak: local server source probe

The [Oak GitHub repository](https://github.com/oakdotspace/oak) at commit
[`4177c2c9339e44daa5f52996d719d9be9f3bc783`](https://github.com/oakdotspace/oak/commit/4177c2c9339e44daa5f52996d719d9be9f3bc783)
contains the CLI and core library, but no tracked `server/` files. Its README
describes a server directory; the pinned Cargo workspace lists core, CLI and
CLI tooling only. The source inspection below ran on 28 December 2026.
Oak's [project-hosted source page](https://oak.space/oak/oak) also describes
a server directory; this probe does not establish whether the two source trees
are mirrors or whether another distribution is available.

**A local server does exist in the release binary: `oak serve`.** The missing `server/` source says nothing about the distributed program. The [adapter](../../adapters/oak.py) runs against it; see the [mapping](MAPPING.md). The hosted service was not tested.

From the Goodput repository, with Git and Python 3 installed:

```sh
git clone --no-checkout https://github.com/oakdotspace/oak.git /tmp/goodput-oak-source
git -C /tmp/goodput-oak-source checkout --detach 4177c2c9339e44daa5f52996d719d9be9f3bc783
python3 docs/oak/probe.py /tmp/goodput-oak-source
```

Use a new, disposable destination if that path already exists. The probe reads only committed Git objects; it does not execute Oak code or use Oak credentials.
