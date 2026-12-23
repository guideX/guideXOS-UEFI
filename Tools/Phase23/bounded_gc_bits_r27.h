#pragma once
// Bounded reader for the NativeAOT v3 GC bit stream (AMD64).
// The caller supplies a readable immutable byte span. Positions are in bits.
#include <cstddef>
#include <cstdint>
#include <limits>
#include <array>

namespace guidexos { namespace gc27 {
class BitReader {
    const std::uint8_t* data_;
    std::size_t bits_, pos_ = 0;
    bool valid_;
public:
    BitReader(const std::uint8_t* data, std::size_t bytes)
        : data_(data), bits_(bytes <= (std::numeric_limits<std::size_t>::max)() / 8 ? bytes * 8 : 0),
          valid_(data != nullptr && bytes <= (std::numeric_limits<std::size_t>::max)() / 8) {}
    std::size_t Position() const { return pos_; }
    bool Valid() const { return valid_; }
    bool Seek(std::size_t pos) {
        if (!valid_ || pos > bits_) { valid_ = false; return false; }
        pos_ = pos;
        return true;
    }
    bool Skip(std::size_t count) {
        if (!valid_ || count > bits_ - pos_) { valid_ = false; return false; }
        pos_ += count;
        return true;
    }
    bool Read(unsigned count, std::uint64_t& value) {
        if (!valid_ || count > 64 || count > bits_ - pos_) { valid_ = false; return false; }
        std::uint64_t result = 0;
        for (unsigned i = 0; i < count; ++i) {
            result |= std::uint64_t((data_[pos_ / 8] >> (pos_ % 8)) & 1u) << i;
            ++pos_;
        }
        value = result;
        return true;
    }
    // NativeAOT writes base payload bits followed by one continuation bit.
    bool Unsigned(unsigned base, std::uint64_t& value) {
        if (!base || base >= 64) { valid_ = false; return false; }
        std::uint64_t result = 0;
        for (unsigned shift = 0; shift <= 64 - base; shift += base) {
            std::uint64_t chunk;
            if (!Read(base + 1, chunk)) return false;
            const auto payload = chunk & ((std::uint64_t(1) << base) - 1);
            if (payload > ((std::numeric_limits<std::uint64_t>::max)() >> shift)) break;
            result |= payload << shift;
            if (!(chunk >> base)) { value = result; return true; }
            if (base > 32 || shift > 64 - base * 2) break;
        }
        valid_ = false;
        return false;
    }
    bool Signed(unsigned base, std::int64_t& value) {
        if (!base || base >= 64) { valid_ = false; return false; }
        std::uint64_t result = 0;
        for (unsigned shift = 0; shift <= 64 - base; shift += base) {
            std::uint64_t chunk;
            if (!Read(base + 1, chunk)) return false;
            auto payload = chunk & ((std::uint64_t(1) << base) - 1);
            if (payload > ((std::numeric_limits<std::uint64_t>::max)() >> shift)) break;
            result |= payload << shift;
            unsigned width = shift + base;
            if (!(chunk >> base)) {
                if (width < 64 && (payload & (std::uint64_t(1) << (base - 1))))
                    result |= (~std::uint64_t(0)) << width;
                // Avoid implementation-defined unsigned-to-signed conversion.
                value = result <= std::uint64_t(INT64_MAX) ? std::int64_t(result)
                    : -1 - std::int64_t(~result);
                return true;
            }
            if (base > 32 || shift > 64 - base * 2) break;
        }
        valid_ = false;
        return false;
    }
};

struct HeaderPrefix {
    bool Slim;
    std::uint32_t Flags, ReturnKind, CodeLength;
};

// Decode the common v3 header prefix. Remaining GC tables are deliberately
// left to the caller at the returned bit position.
inline bool ReadHeaderPrefix(BitReader& reader, HeaderPrefix& out) {
    std::uint64_t fat, flags, returnKind, length;
    if (!reader.Read(1, fat)) return false;
    const bool slim = fat == 0;
    if (!reader.Read(slim ? 1 : 10, flags) ||
        !reader.Read(slim ? 2 : 4, returnKind) ||
        !reader.Unsigned(8, length) || !length || length > UINT32_MAX)
        return false;
    HeaderPrefix result{slim, std::uint32_t(slim ? (flags ? 0x40 : 0) : flags),
                        std::uint32_t(returnKind), std::uint32_t(length)};
    out = result;
    return true;
}

// Decode the v3 header and skip the safepoint and interruptible-range tables.
// On success the reader is positioned at the slot table.
struct SafePoints { std::size_t Position; std::uint32_t Count; unsigned Width; };
struct InterruptiblePosition { bool Found; std::uint64_t Offset, Length; };
inline bool ReadToSlots(BitReader& r, HeaderPrefix& out, SafePoints* points = nullptr,
                        std::uint32_t codeOffset = UINT32_MAX, InterruptiblePosition* location = nullptr) {
    HeaderPrefix h{};
    if (!ReadHeaderPrefix(r, h) || (h.Flags & ~0x3fdu)) return false;
    std::uint64_t u;
    std::int64_t s;
    if (!h.Slim) {
        const bool cookie = (h.Flags & 4) != 0;
        const bool generic = (h.Flags & 0x30) != 0;
        if ((cookie || generic) && !r.Unsigned(5, u)) return false;
        if (cookie && !r.Unsigned(3, u)) return false;
        if (cookie && !r.Signed(6, s)) return false;
        if ((h.Flags & 8) && !r.Signed(6, s)) return false;
        if (generic && !r.Signed(6, s)) return false;
        if ((h.Flags & 0x40) && !r.Unsigned(3, u)) return false;
        if ((h.Flags & 0x100) && !r.Unsigned(4, u)) return false;
        if ((h.Flags & 0x200) && !r.Signed(6, s)) return false;
        // AMD64 includes the fixed outgoing scratch area field.
        if (!r.Unsigned(3, u)) return false;
    }
    std::uint64_t safeCount, rangeCount = 0;
    if (!r.Unsigned(2, safeCount) || (!h.Slim && !r.Unsigned(1, rangeCount)) ||
        safeCount > h.CodeLength || rangeCount > h.CodeLength) return false;
    unsigned width = 0;
    for (std::uint32_t n = h.CodeLength - 1; n; n >>= 1) ++width;
    if (points) *points = {r.Position(), std::uint32_t(safeCount), width};
    if (width && safeCount > (std::numeric_limits<std::size_t>::max)() / width) return false;
    if (!r.Skip(static_cast<std::size_t>(safeCount) * width)) return false;
    std::uint64_t end = 0, total = 0;
    InterruptiblePosition position{};
    for (std::uint64_t i = 0; i < rangeCount; ++i) {
        std::uint64_t startDelta, lengthMinusOne;
        if (!r.Unsigned(6, startDelta) || !r.Unsigned(6, lengthMinusOne) ||
            startDelta > h.CodeLength - end) return false;
        end += startDelta;
        if (lengthMinusOne >= h.CodeLength - end) return false;
        const std::uint64_t start = end;
        end += lengthMinusOne + 1;
        if (codeOffset >= start && codeOffset < end) {
            position.Found = true;
            position.Offset = total + codeOffset - start;
        }
        total += end - start;
    }
    position.Length = total;
    if (location) *location = position;
    out = h;
    return true;
}

struct SlotCounts { std::uint32_t Registers, Stack, Untracked; };
struct SlotDescriptor {
    bool Register;
    std::uint32_t RegisterNumber;
    std::int32_t StackOffset;
    std::uint8_t StackBase, Flags;
};
// Validate the slot descriptor stream without reporting roots. Liveness
// decoding must use the same bounds and separately validate the live map.
// Descriptor contents are usable only when the function returns true.
inline bool ReadSlotTable(BitReader& r, SlotCounts& out, SlotDescriptor* descriptors = nullptr,
                          std::size_t capacity = 0) {
    std::uint64_t regs = 0, stack = 0, untracked = 0, present, value, flags = 0;
    std::int64_t signedValue;
    if (!r.Read(1, present) || (present && !r.Unsigned(2, regs)) ||
        !r.Read(1, present) || (present && (!r.Unsigned(2, stack) || !r.Unsigned(1, untracked))))
        return false;
    // Bound work and avoid overflow before entering descriptor loops.
    // A register can have multiple descriptors with different GC flags.
    if (regs > 64 || stack > 4096 || untracked > 4096 || stack + untracked > 4096) return false;
    if (descriptors && capacity < regs + stack + untracked) return false;
    std::uint64_t reg = 0;
    for (std::uint64_t i = 0; i < regs; ++i) {
        if (!i || flags) {
            if (!r.Unsigned(3, reg) || !r.Read(2, flags)) return false;
        } else {
            if (!r.Unsigned(2, value) || value >= 16 || reg + value + 1 >= 16) return false;
            reg += value + 1;
        }
        if (reg >= 16) return false;
        if (descriptors) descriptors[i] = {true, std::uint32_t(reg), 0, 0, std::uint8_t(flags)};
    }
    for (unsigned group = 0; group < 2; ++group) {
        const std::uint64_t count = group ? untracked : stack;
        std::int64_t offset = 0;
        flags = 0;
        for (std::uint64_t i = 0; i < count; ++i) {
            if (!r.Read(2, value) || value > 2) return false;
            const auto base = std::uint8_t(value);
            if (!i || flags) {
                if (!r.Signed(6, signedValue) || signedValue < INT32_MIN / 8 ||
                    signedValue > INT32_MAX / 8 || !r.Read(2, flags)) return false;
                offset = signedValue;
            } else {
                if (!r.Unsigned(4, value) || value > std::uint64_t(INT32_MAX / 8) ||
                    offset > INT32_MAX / 8 - std::int64_t(value)) return false;
                offset += std::int64_t(value);
            }
            if (descriptors) {
                const std::size_t index = std::size_t(regs + (group ? stack : 0) + i);
                descriptors[index] = {false, 0, std::int32_t(offset * 8), base, std::uint8_t(flags)};
            }
        }
    }
    out = {std::uint32_t(regs), std::uint32_t(stack), std::uint32_t(untracked)};
    return true;
}

enum class LiveStatus { Ok, NoSafePoint, Invalid };

inline bool ReadBitVector(BitReader& r, std::size_t count, std::uint8_t* bits) {
    std::uint64_t v;
    if (!r.Read(1, v)) return false;
    if (!v) {
        for (std::size_t i = 0; i < count; ++i) {
            if (!r.Read(1, v)) return false;
            bits[i] = std::uint8_t(v);
        }
        return true;
    }
    if (!r.Read(1, v)) return false;
    bool skip = v == 0, report = true;
    std::uint64_t pos;
    if (!r.Unsigned(skip ? 4 : 2, pos) || pos > count) return false;
    skip = !skip;
    while (pos < count) {
        std::uint64_t run;
        if (!r.Unsigned(skip ? 4 : 2, run) || run >= count - pos) return false;
        ++run;
        if (report) for (std::uint64_t i = 0; i < run; ++i) bits[std::size_t(pos + i)] = 1;
        pos += run;
        skip = !skip;
        report = !report;
    }
    return true;
}

// Decode a fully interruptible chunk. Location is the normalized offset in
// the concatenation of interruptible ranges, as returned by ReadToSlots.
inline LiveStatus InterruptibleLive(BitReader r, InterruptiblePosition location, SlotCounts slots,
                                    std::uint8_t* output, std::size_t capacity) {
    const std::uint64_t count64 = std::uint64_t(slots.Registers) + slots.Stack;
    if (!output || count64 > 4160 || capacity < count64) return LiveStatus::Invalid;
    if (!location.Found) return LiveStatus::NoSafePoint;
    if (location.Offset >= location.Length || location.Length > UINT32_MAX) return LiveStatus::Invalid;
    const std::size_t count = std::size_t(count64);
    if (!count) return LiveStatus::Ok;
    std::array<std::uint8_t, 4160> live{}, could{};
    std::uint64_t width;
    if (!r.Unsigned(3, width) || width > 32) return LiveStatus::Invalid;
    if (width && count) {
        const std::size_t chunks = std::size_t((location.Length + 63) / 64);
        const std::size_t target = std::size_t(location.Offset / 64);
        const std::size_t table = r.Position();
        if (table > (std::numeric_limits<std::size_t>::max)() - 7 ||
            chunks > ((std::numeric_limits<std::size_t>::max)() - table - 7) / width)
            return LiveStatus::Invalid;
        const std::size_t start = (table + chunks * std::size_t(width) + 7) & ~std::size_t(7);
        if (!r.Skip(chunks * std::size_t(width))) return LiveStatus::Invalid;
        std::uint64_t pointer = 0;
        std::size_t chunk = target;
        for (;;) {
            if (!r.Seek(table + chunk * std::size_t(width)) || !r.Read(unsigned(width), pointer))
                return LiveStatus::Invalid;
            if (pointer || !chunk) break;
            --chunk;
        }
        if (pointer) {
            if (pointer - 1 > (std::numeric_limits<std::size_t>::max)() - start ||
                !r.Seek(start + std::size_t(pointer - 1)) ||
                !ReadBitVector(r, count, could.data())) return LiveStatus::Invalid;
            for (std::size_t i = 0; i < count; ++i) {
                if (!could[i]) continue;
                std::uint64_t state;
                if (!r.Read(1, state)) return LiveStatus::Invalid;
                if (chunk == target) {
                    for (;;) {
                        std::uint64_t more, transition;
                        if (!r.Read(1, more)) return LiveStatus::Invalid;
                        if (!more) break;
                        if (!r.Read(6, transition) || !transition) return LiveStatus::Invalid;
                        if (transition > location.Offset % 64) state ^= 1;
                    }
                }
                live[i] = std::uint8_t(state);
            }
        }
    }
    for (std::size_t i = 0; i < count; ++i) output[i] = live[i];
    return LiveStatus::Ok;
}

// Decode the partially interruptible live map at an encoded safepoint.
// The output contains tracked slot indices as bits. Untracked slots are
// reported separately by the caller according to the frame flags.
inline LiveStatus SafePointLive(BitReader reader, SafePoints points, SlotCounts slots,
                                std::uint32_t offset, std::uint8_t* output, std::size_t capacity) {
    const std::uint64_t count64 = std::uint64_t(slots.Registers) + slots.Stack;
    if (!output || count64 > 4112 || capacity < count64) return LiveStatus::Invalid;
    const std::size_t count = std::size_t(count64);
    std::array<std::uint8_t, 4112> live{};
    BitReader states = reader;
    if (!points.Count) return LiveStatus::NoSafePoint;
    if (points.Width > 32 || !reader.Seek(points.Position)) return LiveStatus::Invalid;
    std::uint32_t index = points.Count;
    std::uint64_t value, previous = 0;
    for (std::uint32_t i = 0; i < points.Count; ++i) {
        if (!reader.Read(points.Width, value) || (i && value <= previous)) return LiveStatus::Invalid;
        if (value == offset) index = i;
        previous = value;
    }
    if (index == points.Count) return LiveStatus::NoSafePoint;
    if (!count) return LiveStatus::Ok;
    if (!states.Read(1, value)) return LiveStatus::Invalid;
    if (!value) {
        if (count && index > (std::numeric_limits<std::size_t>::max)() / count)
            return LiveStatus::Invalid;
        if (!states.Skip(std::size_t(index) * count)) return LiveStatus::Invalid;
        for (std::size_t i = 0; i < count; ++i) {
            if (!states.Read(1, value)) return LiveStatus::Invalid;
            live[i] = std::uint8_t(value);
        }
    } else {
        std::uint64_t width;
        if (!states.Unsigned(3, width) || width >= 32) return LiveStatus::Invalid;
        ++width;
        const std::size_t table = states.Position();
        if (table > (std::numeric_limits<std::size_t>::max)() / 2 ||
            index > (std::numeric_limits<std::size_t>::max)() / width)
            return LiveStatus::Invalid;
        if (!states.Skip(std::size_t(index) * std::size_t(width)) ||
            !states.Read(unsigned(width), value)) return LiveStatus::Invalid;
        // The live state area starts at the next byte after the offset table.
        if (points.Count > ((std::numeric_limits<std::size_t>::max)() - table - 7) / width)
            return LiveStatus::Invalid;
        const std::size_t start = (table + std::size_t(points.Count) * std::size_t(width) + 7) & ~std::size_t(7);
        if (value > (std::numeric_limits<std::size_t>::max)() - start ||
            !states.Seek(start + std::size_t(value)) || !states.Read(1, value))
            return LiveStatus::Invalid;
        if (!value) {
            for (std::size_t i = 0; i < count; ++i) {
                if (!states.Read(1, value)) return LiveStatus::Invalid;
                live[i] = std::uint8_t(value);
            }
        } else {
            if (!states.Read(1, value)) return LiveStatus::Invalid;
            bool skip = value == 0, report = true;
            std::uint64_t pos;
            if (!states.Unsigned(skip ? 4 : 2, pos) || pos > count) return LiveStatus::Invalid;
            skip = !skip;
            while (pos < count) {
                std::uint64_t run;
                if (!states.Unsigned(skip ? 4 : 2, run) || run >= count - pos)
                    return LiveStatus::Invalid;
                ++run;
                if (report) for (std::uint64_t i = 0; i < run; ++i) live[std::size_t(pos + i)] = 1;
                pos += run;
                skip = !skip;
                report = !report;
            }
        }
    }
    for (std::size_t i = 0; i < count; ++i) output[i] = live[i];
    return LiveStatus::Ok;
}
}} // namespace guidexos::gc27
