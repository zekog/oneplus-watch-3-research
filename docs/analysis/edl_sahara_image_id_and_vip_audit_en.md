# Sahara image IDs and VIP profile audit

This is the English version of the analysis note. It records that the live
Watch 3 trace requested Sahara image ID 13, that `Setting.xml` maps ID 13 to
`prog_firehose_ddr.elf`, and that IDs 14 and 15 are separate MCU update
programmers. The one-image path in qdlrs also maps a requested ID to its only
image, so ID 21 is not the cause of the observed failure.

The extracted XML files describe package contents, project selection, partition
programming, and GPT patching. They do not contain a VIP signature blob or a
Firehose `configure` command. `ProFile.xml` lists the signed digest tables and
copies digest-table values into its `sha256` attributes; those values are not
ordinary payload hashes. Its `IsDownloadConfigSignedVer="0"` and
`IsVerifyCdtVer="0"` fields describe the service package mode and do not remove
the VIP logic from the loaded Firehose programmer.

“Fake XML” therefore remains unresolved. It may mean reproducing the vendor
tool's exact command bytes, selecting a project/profile variant, or producing a
command whose hash is already present in the signed table. The current evidence
supports an OPPO VIP command/signature problem after the digest table, not a
Sahara image-ID problem. Continue with offline XML/hash comparison and loader
analysis; do not repeat the unchanged digest-only live probe.
