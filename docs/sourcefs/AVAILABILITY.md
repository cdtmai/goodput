# SourceFS: availability and protocol

Checked on 29 December 2026. We have not installed or run SourceFS. Everything below is what its vendor or AWS has published.

**Result: we found no way to get it without contacting the vendor, so there is no adapter and no B2 arm.**

## Availability

- We found no public download, install command, documentation, price or licence. The [deployment page](https://www.source.dev/deployment) offers a managed service or a deployment in your own cloud account, both by "Get in touch". The [demo page](https://www.source.dev/demo) says the company is partnering with select organisations.
- The vendor's [GitHub organisation](https://github.com/sourcedotdev) lists no public repositories.
- An [AWS blog post](https://aws.amazon.com/blogs/industries/accelerating-android-builds-on-aws-from-3-hours-to-under-5-minutes-with-sourcefs/) of 9 May 2026, co-written with the vendor, says it can be mounted on Linux kernel 6.9 or newer. We found no mention of macOS support.

## Protocol, as far as it is described

From [Beyond the Git bottleneck](https://www.source.dev/journal/beyond-the-git-bottleneck):

- A virtual filesystem materialises a file when it is first needed, for example on `open()`. The article does not name the mechanism.
- On first checkout it requests a shallow, partial clone (commits and trees, no blobs) from the Git server.
- A SourceFS backend caches raw Git objects and acts as a mirror. Its wire protocol is not published.
- The CLI wraps Git and Repo. The vendor says standard Git operations, worktrees, submodules and Git LFS work.
- The article covers reads and checkouts. It does not say how local edits, commits or pushes behave.

## Vendor claims

On the Android Open Source Project the article reports 26 times faster checkout, 99.9% less network transfer and local disk use down from 120 GB to 307 MB, against regular Git. It does not give the commit, Git version, clone options, hardware, network or number of runs, and one passage says 99% for network transfer. These figures say nothing yet about Goodput's workloads, which use tiny generated repositories.

## What would unblock a test

Access from the vendor, a Linux host with kernel 6.9 or newer, and terms that let us publish the results. The [feasibility note](FEASIBILITY.md) sets out the checks and controls for a comparison. Its baseline should include Git's own partial clone and sparse checkout, not only a full clone.
