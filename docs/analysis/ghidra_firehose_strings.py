# Ghidra 12.1 Jython post-script: decompile functions that reference key Firehose strings.
from ghidra.app.decompiler import DecompInterface
from ghidra.util.task import ConsoleTaskMonitor

needles = [
    "Secure Boot is not enabled on the HW",
    "Secure Boot *not* enabled BUT VIP *is* enabled",
    "VIP is enabled, receiving the signed table",
    "VIP table accepted",
    "VIP data verified table",
    "Authentication of signed hash failed",
    "ProjectWrite",
    "ProjectRead",
    "DigestWrite",
    "DigestRead",
    "handle_verify",
    "handle_program",
    "handle_erase",
    "Received XML command",
    "Error in packet",
]

monitor = ConsoleTaskMonitor()
listing = currentProgram.getListing()
memory = currentProgram.getMemory()
referenceManager = currentProgram.getReferenceManager()
functionManager = currentProgram.getFunctionManager()
decompiler = DecompInterface()
decompiler.openProgram(currentProgram)

hits = {}
it = listing.getDefinedData(True)
while it.hasNext() and not monitor.isCancelled():
    data = it.next()
    value = data.getValue()
    if value is None:
        continue
    text = str(value)
    if not text:
        continue
    for needle in needles:
        if needle.lower() in text.lower():
            hits.setdefault(needle, []).append((data.getAddress(), text))

print("=== MATCHING STRINGS ===")
functions = {}
for needle in needles:
    for address, text in hits.get(needle, []):
        print("STRING", needle, address, repr(text[:300]))
        refs = referenceManager.getReferencesTo(address)
        while refs.hasNext():
            ref = refs.next()
            caller = functionManager.getFunctionContaining(ref.getFromAddress())
            if caller is None:
                continue
            functions[caller.getEntryPoint()] = caller

print("=== REFERENCING FUNCTIONS ===")
for entry in sorted(functions.keys()):
    function = functions[entry]
    print("\n--- FUNCTION", function.getName(), entry, "---")
    result = decompiler.decompileFunction(function, 60, monitor)
    if result is None or not result.decompileCompleted():
        print("DECOMPILE_FAILED", result.getErrorMessage() if result else "no result")
    else:
        print(result.getDecompiledFunction().getC())

print("=== ALL DEFINED FUNCTIONS ===")
it = functionManager.getFunctions(True)
count = 0
while it.hasNext():
    f = it.next()
    if count < 200:
        print(f.getEntryPoint(), f.getName(), f.getBody().getNumAddresses())
    count += 1
print("FUNCTION_COUNT", count)
