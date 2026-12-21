# The NT layer: impossible.ko

`impossible.ko` gives programs the parts of the Windows NT kernel that Linux does not have. Programs reach it through `/dev/impossible`.

The first version below is small and works: it reports its features and answers one NT service, `NtQuerySystemTime`. The rest of this document says what is added and in what order.

## What belongs here

A service goes into this module when at least one of these is true:

- Several processes must share it and must not be able to corrupt it, such as a named object.
- It must keep its promise when a process dies, such as closing handles.
- It enforces a right the calling process must not be able to skip, such as a token check.

Everything else stays in Wine or in a service. Wine already implements most of the NT interface through its own server process, `wineserver`. Moving a service into the kernel pays off only for speed, or for sharing between Wine, EIF programs and native programs.

## Interface, version 1

```c
/* file: pkgs/impossible-kmod/impossible.h */
/* SPDX-License-Identifier: GPL-2.0-only WITH Linux-syscall-note */
#ifndef _UAPI_IMPOSSIBLE_H
#define _UAPI_IMPOSSIBLE_H

#include <linux/ioctl.h>
#include <linux/types.h>

#define IMP_ABI_VERSION 1

/* Bits of imp_info.features. A program tests a bit, never a version. */
#define IMP_FEAT_NTCALL (1ULL << 0)

struct imp_info {
	__u32 size;	/* in: sizeof(struct imp_info) of the caller */
	__u32 abi;	/* out */
	__aligned_u64 features;	/* out */
};

/* Sixteen slots, because NtAlpcConnectPort alone takes eleven arguments. */
#define IMP_NT_MAX_ARGS 16

struct imp_ntcall {
	__u32 size;	/* in: sizeof(struct imp_ntcall) of the caller */
	__u32 service;	/* in: number from service_numbers.h */
	__u32 nargs;	/* in */
	__u32 status;	/* out: NTSTATUS */
	__aligned_u64 args[IMP_NT_MAX_ARGS];
};

#define IMP_IOC_INFO	_IOWR('I', 0x00, struct imp_info)
#define IMP_IOC_NTCALL	_IOWR('I', 0x01, struct imp_ntcall)

#endif
```

Rules for changing it:

- A released structure never changes. A new structure gets a new `ioctl` number.
- A program tests a bit in `features`. It does not compare versions.
- NT service numbers are those of `service_numbers.h` in Impossible OS, which defines 479 of them. A number is never reused.
- Sixteen argument slots are carried from the start. Impossible OS is limited to six per call, and its own documentation names that as what blocks full ALPC, where `NtAlpcConnectPort` takes eleven.

## Source of the first version

```c
/* file: pkgs/impossible-kmod/imp_main.c */
// SPDX-License-Identifier: GPL-2.0-only
/* /dev/impossible: the entry point of the DAW-OS NT layer. */
#include <linux/array_size.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/nospec.h>
#include <linux/timekeeping.h>
#include <linux/uaccess.h>

#include "impossible.h"

#define STATUS_SUCCESS			0x00000000u
#define STATUS_NOT_IMPLEMENTED		0xC0000002u
#define STATUS_ACCESS_VIOLATION		0xC0000005u
#define STATUS_INVALID_PARAMETER	0xC000000Du

/* 100 ns intervals between 1601-01-01 and 1970-01-01. */
#define NT_EPOCH_OFFSET	116444736000000000LL

typedef u32 (*imp_service_fn)(struct file *file, const u64 *args);

struct imp_service {
	imp_service_fn fn;
	u32 nargs;
};

/* NtQuerySystemTime(PLARGE_INTEGER SystemTime) */
static u32 imp_nt_query_system_time(struct file *file, const u64 *args)
{
	s64 now = ktime_get_real_ns() / 100 + NT_EPOCH_OFFSET;

	if (put_user(now, (s64 __user *)u64_to_user_ptr(args[0])))
		return STATUS_ACCESS_VIOLATION;
	return STATUS_SUCCESS;
}

/* Indexed by service number. An empty slot is STATUS_NOT_IMPLEMENTED. */
static const struct imp_service imp_services[] = {
	[0x00F0] = { imp_nt_query_system_time, 1 },
};

static u32 imp_dispatch(struct file *file, const struct imp_ntcall *call)
{
	const struct imp_service *svc;
	u32 nr = call->service;

	if (nr >= ARRAY_SIZE(imp_services))
		return STATUS_NOT_IMPLEMENTED;
	svc = &imp_services[array_index_nospec(nr, ARRAY_SIZE(imp_services))];
	if (!svc->fn)
		return STATUS_NOT_IMPLEMENTED;
	if (call->nargs != svc->nargs)
		return STATUS_INVALID_PARAMETER;
	return svc->fn(file, call->args);
}

static long imp_ioctl(struct file *file, unsigned int cmd, unsigned long arg)
{
	void __user *uptr = (void __user *)arg;

	switch (cmd) {
	case IMP_IOC_INFO: {
		struct imp_info info;

		if (copy_from_user(&info, uptr, sizeof(info)))
			return -EFAULT;
		if (info.size != sizeof(info))
			return -EINVAL;
		info.abi = IMP_ABI_VERSION;
		info.features = IMP_FEAT_NTCALL;
		return copy_to_user(uptr, &info, sizeof(info)) ? -EFAULT : 0;
	}
	case IMP_IOC_NTCALL: {
		struct imp_ntcall call;

		if (copy_from_user(&call, uptr, sizeof(call)))
			return -EFAULT;
		if (call.size != sizeof(call) || call.nargs > IMP_NT_MAX_ARGS)
			return -EINVAL;
		call.status = imp_dispatch(file, &call);
		return copy_to_user(uptr, &call, sizeof(call)) ? -EFAULT : 0;
	}
	default:
		return -ENOTTY;
	}
}

static const struct file_operations imp_fops = {
	.owner = THIS_MODULE,
	.unlocked_ioctl = imp_ioctl,
	.compat_ioctl = compat_ptr_ioctl,
};

static struct miscdevice imp_device = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "impossible",
	.fops = &imp_fops,
	.mode = 0660,
};
module_misc_device(imp_device);

MODULE_DESCRIPTION("DAW-OS NT layer");
MODULE_LICENSE("GPL");
```

```c
/* file: pkgs/impossible-kmod/imp-selftest.c */
// SPDX-License-Identifier: GPL-2.0-only
/* Exit code 0 when /dev/impossible behaves as documented. */
#include <fcntl.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <time.h>

#include "impossible.h"

#define CHECK(cond) \
	do { if (!(cond)) { printf("FAIL %s\n", #cond); return 1; } } while (0)

int main(void)
{
	struct imp_info info = { .size = sizeof(info) };
	long long nt = 0;
	struct imp_ntcall call = {
		.size = sizeof(call), .service = 0x00F0, .nargs = 1,
		.args = { (unsigned long)&nt },
	};
	int fd = open("/dev/impossible", O_RDWR | O_CLOEXEC);

	CHECK(fd >= 0);
	CHECK(ioctl(fd, IMP_IOC_INFO, &info) == 0);
	CHECK(info.abi == IMP_ABI_VERSION);
	CHECK(info.features & IMP_FEAT_NTCALL);

	CHECK(ioctl(fd, IMP_IOC_NTCALL, &call) == 0);
	CHECK(call.status == 0);
	CHECK(nt / 10000000 - 11644473600LL - time(NULL) <= 1);

	call.args[0] = 8;		/* a bad pointer is a status, not a crash */
	CHECK(ioctl(fd, IMP_IOC_NTCALL, &call) == 0);
	CHECK(call.status == 0xC0000005u);

	call.service = 0xFFFFFFFFu;	/* an unknown service is a status too */
	CHECK(ioctl(fd, IMP_IOC_NTCALL, &call) == 0);
	CHECK(call.status == 0xC0000002u);

	info.size = 4;
	CHECK(ioctl(fd, IMP_IOC_INFO, &info) == -1);
	puts("imp-selftest: ok");
	return 0;
}
```

## Components to add

### 1. Objects and handles: `imp_ob`

| Subject | Design |
| --- | --- |
| Object | Type, reference count (`kref`), optional name, optional security descriptor. Freed after an RCU grace period |
| Handle table | One per open of `/dev/impossible`, held in an `xarray`. Handles are multiples of 4, as on Windows. Default limit 16,384, the Impossible OS value |
| Lookup | Finding a handle and taking its reference is one step under RCU. In Impossible OS these are two steps, which its documentation lists as an open gap |
| Process exit | Closing the file closes every handle. No separate cleanup is needed |
| Fork | The file is opened with `O_CLOEXEC`, and a child opens its own |
| Names | Directories and symbolic links under `\`, with `\BaseNamedObjects`, `\Sessions\<n>`, `\RPC Control` and `\Notifications`. A shared limit on link depth stops loops |
| Services | `NtClose` `0x0000`, `NtDuplicateObject` `0x0001`, `NtQueryObject` `0x0002`, directory and link calls |

### 2. Waiting: use `ntsync`, do not rewrite it

Linux 6.18 has [`ntsync`](https://docs.kernel.org/userspace-api/ntsync.html): semaphores, mutexes, events, wait-any and wait-all with NT behaviour. It has no names and no rights. `imp_ob` adds those by storing a reference to an `ntsync` object under a name.

One rule shapes the design: `ntsync` objects work together only when they come from the same open of `/dev/ntsync`. So `imp_ob` needs one `ntsync` instance per session, shared by all processes of that session.

### 3. Notifications: `imp_knf`

A notification state is a named value of at most 4,096 bytes with a number that rises on every change. The number lets a reader see that it missed updates.

| Operation | Behaviour |
| --- | --- |
| Create | Temporary for any user. Permanent needs `CAP_SYS_ADMIN` |
| Publish | Optional "only if the number is still N" |
| Subscribe | Returns a file descriptor that works with `poll` |
| Query | Returns the value and its number |

It is the best first component after objects: small, useful to the desktop for theme and power changes, and easy to test.

### 4. Messages: `imp_alpc`

ALPC is request and reply between a client and a named server port. The services are `NtAlpcCreatePort` `0x010F`, `NtAlpcConnectPort` `0x0110`, `NtAlpcAcceptConnectPort` `0x0112`, `NtAlpcSendWaitReceivePort` `0x0113` and `NtAlpcDisconnectPort` `0x0114`.

- Small messages are copied once, sender to receiver.
- Large data uses a shared `memfd`, not a copy through the kernel.
- Each queue has a byte limit charged to the sender's memory cgroup, so a client cannot exhaust kernel memory.
- When either side dies, every waiting call returns `STATUS_PORT_DISCONNECTED`.
- The client's token is captured when it connects.

### 5. Security: `imp_se`

Tokens hold a user SID, group SIDs, privileges and an integrity level. The missing piece in Impossible OS is `SeAccessCheck`, the function that compares a token with an access list. Here it comes first, because names and ports are not safe to share without it.

| Check, in order | Result |
| --- | --- |
| Integrity level of the caller is below the object's | write refused |
| Caller owns the object | may read and change its access list |
| Deny entries, then allow entries | rights granted |
| Restricted token | the check runs a second time with the restricting SIDs |

A Linux user maps to one SID, derived from the machine's identifier and the user number. Membership of `wheel` maps to Administrators, disabled in the token until the user elevates. This protects NT objects only and never widens Linux rights.

### 6. Registry: later, and only the shared part

The registry stays in user space. Wine's own registry comes first. `impd` replaces it when EIF programs and the desktop need the same keys. It keeps files on disk, answers over ALPC and announces changes through `imp_knf`.

## Clients

| Client | How it reaches the module |
| --- | --- |
| EIF programs | `eif-run` turns each import, which is a service number, into an `IMP_IOC_NTCALL` |
| Desktop shell, `impd` | A small C library, `libimpossible` |
| Windows programs | Through Wine unchanged. Patching Wine's `ntdll` to use the module is optional and comes last |

EIF is the natural first client. Its format imports service numbers directly, so no DLLs are involved. The header is 64 bytes and starts with `EIF!`. `eif-run` is a user program, so it may reuse `eif_parse.c` from Impossible OS under GPL-3.0.

## Tracing

Each service call has one tracepoint with the service number, status and duration. The result is the counterpart of ETW system call events:

```bash
sudo trace-cmd record -e impossible:nt_call ./program
```
