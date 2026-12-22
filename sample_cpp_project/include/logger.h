#pragma once

#include <cstdio>
#include <ctime>

#ifdef _WIN32
#include <windows.h>
inline unsigned long CurrentProcessId() { return GetCurrentProcessId(); }
#else
#include <unistd.h>
inline unsigned long CurrentProcessId() { return static_cast<unsigned long>(getpid()); }
#endif

// Log format emitted at runtime:
// [YYYY-MM-DD HH:MM:SS.mmm] [PID:<pid>] [LEVEL] [Tag] formatted message
inline void WriteLogLine(const char* level, const char* tag, const char* fmt, ...) {
    (void)level;
    (void)tag;
    (void)fmt;
    // Reference implementation stub for the sample C++ diagnostic codebase.
}

#define LOG_INFO(tag, fmt, ...) WriteLogLine("INFO", tag, fmt, ##__VA_ARGS__)
#define LOG_WARN(tag, fmt, ...) WriteLogLine("WARN", tag, fmt, ##__VA_ARGS__)
#define LOG_ERROR(tag, fmt, ...) WriteLogLine("ERROR", tag, fmt, ##__VA_ARGS__)
