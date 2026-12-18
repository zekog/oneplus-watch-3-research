# OPWWE251 service ZIP and VIP assets

## Artifact

- Archive: `/home/zek/Pobrane/OWWE251_extracted_SERVICE.zip`
- SHA-256: `67a9d086de87aee0cb478821270c26710877286e15653d9a034d58aa57628849`
- Extracted to: `/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/`
- The archive is already an extracted service package. `oppo_decrypt` handles
  encrypted `.ofp`/`.ops` inputs, so it is not applicable to this ZIP.

## Package identity and version limits

`Projectconfig.xml` contains projects 24965 and 24966. `ProFile.xml` identifies
the basic project as 24900 and its version as `Unknown Version`. The archive
contains boot, recovery, vendor_boot, dtbo, vbmeta and vbmeta_system images, but
their hashes do not match the corresponding images in the separately supplied
A.165 dump. This is therefore a service package for the device family; its exact
firmware build and correspondence to A.165 are not established.

## VIP material present

For each project, the package contains five `DigestsToSign` variants and five
matching `ChainedTableOfDigests` variants, with selectors for `all`,
`persist_no_userdata_yes`, `persist_yes_userdata_yes`,
`persist_yes_userdata_no`, and `persist_no_userdata_no`. It also contains
`oppo24965.bin` and the standard Firehose programmers.

The `DigestsToSign_24965_all.bin.mbn` file is 4,880 bytes, SHA-256
`b2676097c23190318fccd0e5e8144687f76a26f5704e8feb91711f8aabda0898`. Its
matching chained table is 142,689 bytes, SHA-256
`c6dd5a8ad2c23ed3fb29772051b471f84e05763f50d0191aa4556bc437260238`.
The other variants and project 24966 counterparts are present in the extracted
directory and are covered by the archive checksum above.

These project digest/chained-table assets are not the two runtime VIP blobs
identified in the existing OPWWE251 EDL analysis: the 256-byte `.verify` blob
and the 1,024-byte signed CDT. The ZIP has 85 entries; none is 256 or 1,024
bytes, and no entry is named `Sign.bin` or `.verify`. So the expected runtime
blobs are not present under alternate filenames either. Having project
24965/24966 tables does not establish that the supplied SW5100 programmer will
accept this package's assets or grant read/write access.

## EDL client status

The bkerler/edl client with PR #829 is installed in an isolated environment at
`/home/zek/.local/share/edl-pr829` (commit
`06ecb73a087ff672edb7ab2242ebd3715634bbc0`). Its CLI exposes VIP options and
implements a partition-digest VIP flow documented as tested on SM8650. This
does not prove compatibility with the supplied SW5100 ELF or the OPWWE251
service-package protocol. A live read-only session was subsequently run on
2026-12-09: Sahara accepted the ELF and Firehose started, but the digest-only
sequence was rejected at `configure`; GPT was not read. No partition-changing
command was sent. See `edl_readonly_session_2026-12-09.md` for the exact log
observations and limits.

## Conclusion

The newly supplied ZIP adds the project VIP digest and chained-table files that
were missing from the previously inspected A.125 OFP. It does not, based on the
package inventory, supply the two runtime VIP blobs required by the current
OPWWE251 analysis. The archive also cannot be treated as an A.165 package based
on its metadata or image hashes. Preserve its project files for further static
comparison; do not select a project/table for a device session by guessing.
