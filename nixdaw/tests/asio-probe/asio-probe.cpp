// Test helper: opens the WineASIO driver as a DAW would and counts audio callbacks.
// Also starts one TIME_CRITICAL thread, so the test can see how Wine schedules it.
// Usage: asio-probe.exe [seconds]
#include <windows.h>
#include <cstdio>
#include <cstdlib>

typedef long AsioLong;

struct BufferInfo { AsioLong isInput; AsioLong channelNum; void *buffers[2]; };
struct Callbacks {
    void (*bufferSwitch)(AsioLong index, AsioLong directProcess);
    void (*sampleRateDidChange)(double rate);
    AsioLong (*asioMessage)(AsioLong selector, AsioLong value, void *message, double *opt);
    void *(*bufferSwitchTimeInfo)(void *time, AsioLong index, AsioLong directProcess);
};

// The order of these functions is the driver's binary interface.
struct IAsio : public IUnknown {
    virtual AsioLong init(void *window) = 0;
    virtual void getDriverName(char *name) = 0;
    virtual AsioLong getDriverVersion() = 0;
    virtual void getErrorMessage(char *text) = 0;
    virtual AsioLong start() = 0;
    virtual AsioLong stop() = 0;
    virtual AsioLong getChannels(AsioLong *inputs, AsioLong *outputs) = 0;
    virtual AsioLong getLatencies(AsioLong *input, AsioLong *output) = 0;
    virtual AsioLong getBufferSize(AsioLong *min, AsioLong *max, AsioLong *preferred, AsioLong *granularity) = 0;
    virtual AsioLong canSampleRate(double rate) = 0;
    virtual AsioLong getSampleRate(double *rate) = 0;
    virtual AsioLong setSampleRate(double rate) = 0;
    virtual AsioLong getClockSources(void *sources, AsioLong *count) = 0;
    virtual AsioLong setClockSource(AsioLong source) = 0;
    virtual AsioLong getSamplePosition(void *samples, void *stamp) = 0;
    virtual AsioLong getChannelInfo(void *info) = 0;
    virtual AsioLong createBuffers(BufferInfo *infos, AsioLong channels, AsioLong size, Callbacks *callbacks) = 0;
    virtual AsioLong disposeBuffers() = 0;
};

static volatile LONG callbackCount = 0;
static void onBuffer(AsioLong, AsioLong) { InterlockedIncrement(&callbackCount); }
static void onRate(double) {}
static AsioLong onMessage(AsioLong, AsioLong, void *, double *) { return 0; }
static void *onTimeInfo(void *time, AsioLong index, AsioLong direct) { onBuffer(index, direct); return time; }

static DWORD WINAPI criticalThread(LPVOID)
{
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
    Sleep(INFINITE);
    return 0;
}

int main(int argc, char **argv)
{
    int seconds = argc > 1 ? atoi(argv[1]) : 5;
    setvbuf(stdout, NULL, _IONBF, 0);
    CreateThread(NULL, 0, criticalThread, NULL, 0, NULL);

    char text[128] = {0};
    DWORD size = sizeof(text) - 1;
    if (RegGetValueA(HKEY_LOCAL_MACHINE, "SOFTWARE\\ASIO\\WineASIO", "CLSID",
                     RRF_RT_REG_SZ, NULL, text, &size) != ERROR_SUCCESS) {
        printf("probe: WineASIO is not registered\n");
        return 2;
    }
    wchar_t wide[128] = {0};
    MultiByteToWideChar(CP_ACP, 0, text, -1, wide, 127);
    CLSID clsid;
    CoInitialize(NULL);
    if (CLSIDFromString(wide, &clsid) != S_OK) { printf("probe: bad CLSID\n"); return 2; }

    IAsio *driver = NULL;
    HRESULT hr = CoCreateInstance(clsid, NULL, CLSCTX_INPROC_SERVER, clsid, (void **)&driver);
    if (hr != S_OK) { printf("probe: cannot load driver (0x%08lx)\n", (unsigned long)hr); return 2; }
    if (!driver->init(NULL)) {
        driver->getErrorMessage(text);
        printf("probe: init failed: %s\n", text);
        return 3;
    }
    AsioLong inputs = 0, outputs = 0, minimum = 0, maximum = 0, preferred = 0, granularity = 0;
    double rate = 0;
    driver->getChannels(&inputs, &outputs);
    driver->getBufferSize(&minimum, &maximum, &preferred, &granularity);
    driver->getSampleRate(&rate);

    BufferInfo infos[2] = {{0, 0, {0, 0}}, {0, 1, {0, 0}}};
    static Callbacks callbacks = {onBuffer, onRate, onMessage, onTimeInfo};
    if (driver->createBuffers(infos, 2, preferred, &callbacks) != 0) { printf("probe: createBuffers failed\n"); return 3; }
    if (driver->start() != 0) { printf("probe: start failed\n"); return 3; }
    printf("probe: running, %ld in, %ld out, buffer %ld, rate %.0f\n", inputs, outputs, preferred, rate);
    Sleep(seconds * 1000);
    LONG counted = callbackCount;
    driver->stop();
    driver->disposeBuffers();
    driver->Release();
    printf("probe: %ld callbacks in %d s (expected about %.0f)\n", counted, seconds,
           preferred ? rate / preferred * seconds : 0.0);
    return counted > 0 ? 0 : 4;
}
