// SPDX-License-Identifier: GPL-2.0-only
/* Example out-of-tree module: /proc/nixdaw reports what the kernel is doing. */
#include <linux/cpumask.h>
#include <linux/module.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/utsname.h>

static int nixdaw_show(struct seq_file *m, void *unused)
{
	seq_printf(m, "release: %s\n", utsname()->release);
	seq_printf(m, "cpus_online: %u\n", num_online_cpus());
	seq_printf(m, "preempt_rt: %d\n", IS_ENABLED(CONFIG_PREEMPT_RT));
	return 0;
}

static int __init nixdaw_init(void)
{
	if (!proc_create_single("nixdaw", 0444, NULL, nixdaw_show))
		return -ENOMEM;
	return 0;
}

static void __exit nixdaw_exit(void)
{
	remove_proc_entry("nixdaw", NULL);
}

module_init(nixdaw_init);
module_exit(nixdaw_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Nix-DAW example module");
