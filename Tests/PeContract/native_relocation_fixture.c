/* Native-only PE format fixture. Never a GUIDEXOS or NativeAOT image. */
volatile unsigned long long fixture_value = 0x12345678;
volatile unsigned long long * volatile fixture_absolute = &fixture_value;

__declspec(noinline) unsigned long long FixtureCallee(unsigned long long value)
{
    return value + *fixture_absolute;
}

__declspec(noinline) unsigned long long FixtureEntry(void)
{
    volatile unsigned long long local[8];
    local[0] = *fixture_absolute;
    return FixtureCallee(local[0]);
}
