; native_stubs.asm
; Minimal native implementations to satisfy ILCompiler link on Windows.
; NOTE: These are STUBS (many are no-ops) to unblock the build.
; Proper implementations should replace these for a working kernel.

[BITS 64]

default rel

section .text

; Module pointer accessor for UEFI boot
; Returns the address of the __Module symbol (module table)
; This is used by KMain to initialize the NativeAOT runtime
extern __Module
extern guidexos_pal_register_bootstrap_stack
global __modules_a
__modules_a:
    lea rax, [rel __Module]
    ret

; === KERNEL ENTRY WRAPPER ===
; Retained as the native entry symbol used by the NativeAOT link configuration.
; Windows x64 ABI: RCX = bootInfo pointer
; The boot handoff prepares the stack and passes RCX through unchanged.
extern KMain
global KMainWrapper
KMainWrapper:
%ifdef UEFI_DIAGNOSTIC_BM1
    ; The boot handoff supplies the normal Microsoft x64 callee-entry stack
    ; geometry. Install an exception table before any managed boot-info read.
    ; The boot-info pointer is kept in a nonvolatile register across this call.
    push r12
    mov r12, rcx
    sub rsp, 0x20
    lea rcx, [rel bm1_kernel_emergency_record]
    call InstallBm1EarlyExceptionIdt
    add rsp, 0x20
    mov rcx, r12
    pop r12
%endif
    ; Register the persistent UEFI bootstrap stack before any managed code can
    ; attach a NativeAOT Thread. BootInfo.Reserved[2] points to the allocated
    ; handoff pages; BootstrapStack follows the 2049-entry page-table list at
    ; byte offset 16400. RSP has the standard x64 entry alignment here.
    push r12
    mov r12, rcx
    sub rsp, 0x30
    mov rax, [r12 + 0xA0]
    test rax, rax
    jz .stack_bounds_registration_failed
    lea rcx, [rax + 0x4010]
    mov rdx, [r12 + 0x1C]    ; BootInfo.MemoryMap
    mov r8,  [r12 + 0x24]    ; BootInfo.MemoryMapEntryCount
    mov r9,  [r12 + 0x2C]    ; BootInfo.MemoryMapDescriptorSize
    mov r10, cr3
    mov [rsp + 0x20], r10    ; fifth Microsoft x64 argument
    call guidexos_pal_register_bootstrap_stack
    add rsp, 0x30
    pop r12
    test al, al
    jz .stack_bounds_halt

    ; The boot handoff already supplies the Microsoft x64 ABI frame.
    jmp KMain

.stack_bounds_registration_failed:
    add rsp, 0x30
    pop r12
.stack_bounds_halt:
    cli
    hlt
    jmp .stack_bounds_halt

; Retained for generated/native startup linkage; diagnostics are intentionally
; emitted by BootConsole and the fault handler instead.
global SerialDebugMarker
SerialDebugMarker:
    ret

global Hlt
Hlt:
    hlt
    ret

global Cli
Cli:
    cli
    ret

global Sti
Sti:
    sti
    ret

; Called directly from the RuntimeExport free wrapper. This NativeAOT wrapper
; saves eight nonvolatile registers and reserves 0x48 bytes before calling us;
; including our call return address, the external caller return address is at
; [rsp+0x90]. Keep this offset aligned with the disassembled free wrapper.
global ReadFreeCallerReturnAddress
ReadFreeCallerReturnAddress:
    mov rax, [rsp + 0x90]
    ret

; Called from the NativeRuntimeMalloc diagnostic wrapper. The current wrapper
; saves eight registers and reserves 0x58 bytes; its caller return address
; (the call from RhpNewArray/RhpNewFast) is at [rsp+0xA0] in this helper frame.
; Keep this offset aligned with the disassembled malloc wrapper.
global ReadMallocCallerReturnAddress
ReadMallocCallerReturnAddress:
    mov rax, [rsp + 0xA0]
    ret

; This deliberately faults only from the opt-in FaultBytesProbe diagnostic.
; The reported RIP is the UD2 below, with recognizable register sentinels.
global TriggerFaultBytesProbe
TriggerFaultBytesProbe:
    mov rax, 0x50001ff
    mov rcx, 0x11111111
    mov rdx, 0x22222222
    mov rbx, 0x33333333
    xor rbp, rbp
    mov rsi, 0x44444444
    mov rdi, 0x55555555
    mov r8,  0x66666666
    mov r9,  0x77777777
    mov r10, 0x88888888
    mov r11, 0x99999999
    mov r12, 0xAAAAAAAA
    mov r13, 0xBBBBBBBB
    mov r14, 0xCCCCCCCC
    mov r15, 0xDDDDDDDD
    ud2
    ret

%ifdef UEFI_DIAGNOSTIC_BM1
; Opt-in BM1FaultTest only. This canonical low-half address is outside every
; range mapped by the UEFI handoff and intentionally raises a real #PF in the
; isolated guest so the BM1 IDT path captures vector, RIP, CR2, and the frame.
global TriggerBm1PageFault
TriggerBm1PageFault:
    mov rax, 0x0000700000000000
    mov rax, [rax]
    ret

; Preserve early BM stage state even before the boot-info handoff record has
; been validated. RCX=stage and RDX=substage (Microsoft x64 ABI).
global SetBm1EarlyStage
SetBm1EarlyStage:
    mov [rel bm1_kernel_emergency_record + 4], ecx
    mov [rel bm1_kernel_emergency_record + 8], edx
    inc dword [rel bm1_kernel_emergency_record + 12]
    ret

; Early BM1 exception table used until the managed IDT has been initialized.
; It has no allocator, runtime, serial, or framebuffer dependency. The handler
; writes the CPU context into a fixed record and halts.
global InstallBm1EarlyExceptionIdt
InstallBm1EarlyExceptionIdt:
    cli
    mov [rel bm1_early_record], rcx
    lea r10, [rel bm1_early_idt]
%macro BM1_INSTALL_GATE 1
    lea r8, [rel bm1_early_isr_%1]
    mov [r10 + (%1 * 16) + 0], r8w
    mov ax, cs
    mov [r10 + (%1 * 16) + 2], ax
    mov byte [r10 + (%1 * 16) + 4], 0
    mov byte [r10 + (%1 * 16) + 5], 0x8E
    mov rax, r8
    shr rax, 16
    mov [r10 + (%1 * 16) + 6], ax
    shr rax, 16
    mov [r10 + (%1 * 16) + 8], eax
    mov dword [r10 + (%1 * 16) + 12], 0
%endmacro
    BM1_INSTALL_GATE 0
    BM1_INSTALL_GATE 1
    BM1_INSTALL_GATE 2
    BM1_INSTALL_GATE 3
    BM1_INSTALL_GATE 4
    BM1_INSTALL_GATE 5
    BM1_INSTALL_GATE 6
    BM1_INSTALL_GATE 7
    BM1_INSTALL_GATE 8
    BM1_INSTALL_GATE 9
    BM1_INSTALL_GATE 10
    BM1_INSTALL_GATE 11
    BM1_INSTALL_GATE 12
    BM1_INSTALL_GATE 13
    BM1_INSTALL_GATE 14
    BM1_INSTALL_GATE 15
    BM1_INSTALL_GATE 16
    BM1_INSTALL_GATE 17
    BM1_INSTALL_GATE 18
    BM1_INSTALL_GATE 19
    BM1_INSTALL_GATE 20
    BM1_INSTALL_GATE 21
    BM1_INSTALL_GATE 22
    BM1_INSTALL_GATE 23
    BM1_INSTALL_GATE 24
    BM1_INSTALL_GATE 25
    BM1_INSTALL_GATE 26
    BM1_INSTALL_GATE 27
    BM1_INSTALL_GATE 28
    BM1_INSTALL_GATE 29
    BM1_INSTALL_GATE 30
    BM1_INSTALL_GATE 31
    mov word [rel bm1_early_idtr], (32 * 16) - 1
    lea rax, [rel bm1_early_idt]
    mov [rel bm1_early_idtr + 2], rax
    lidt [rel bm1_early_idtr]
    ret

%macro BM1_EARLY_ISR_NO_ERROR 1
global bm1_early_isr_%1
bm1_early_isr_%1:
    push qword 0
    push qword %1
    jmp bm1_early_exception_common
%endmacro

%macro BM1_EARLY_ISR_ERROR 1
global bm1_early_isr_%1
bm1_early_isr_%1:
    push qword %1
    jmp bm1_early_exception_common
%endmacro

BM1_EARLY_ISR_NO_ERROR 0
BM1_EARLY_ISR_NO_ERROR 1
BM1_EARLY_ISR_NO_ERROR 2
BM1_EARLY_ISR_NO_ERROR 3
BM1_EARLY_ISR_NO_ERROR 4
BM1_EARLY_ISR_NO_ERROR 5
BM1_EARLY_ISR_NO_ERROR 6
BM1_EARLY_ISR_NO_ERROR 7
BM1_EARLY_ISR_ERROR 8
BM1_EARLY_ISR_NO_ERROR 9
BM1_EARLY_ISR_ERROR 10
BM1_EARLY_ISR_ERROR 11
BM1_EARLY_ISR_ERROR 12
BM1_EARLY_ISR_ERROR 13
BM1_EARLY_ISR_ERROR 14
BM1_EARLY_ISR_NO_ERROR 15
BM1_EARLY_ISR_NO_ERROR 16
BM1_EARLY_ISR_ERROR 17
BM1_EARLY_ISR_NO_ERROR 18
BM1_EARLY_ISR_NO_ERROR 19
BM1_EARLY_ISR_NO_ERROR 20
BM1_EARLY_ISR_ERROR 21
BM1_EARLY_ISR_NO_ERROR 22
BM1_EARLY_ISR_NO_ERROR 23
BM1_EARLY_ISR_NO_ERROR 24
BM1_EARLY_ISR_NO_ERROR 25
BM1_EARLY_ISR_NO_ERROR 26
BM1_EARLY_ISR_NO_ERROR 27
BM1_EARLY_ISR_NO_ERROR 28
BM1_EARLY_ISR_ERROR 29
BM1_EARLY_ISR_ERROR 30
BM1_EARLY_ISR_NO_ERROR 31

bm1_early_exception_common:
    cli
    mov rdi, [rel bm1_early_record]
    test rdi, rdi
    jz .bm1_early_halt
    mov edx, [rsp]
    mov [rdi + 16], edx             ; FaultVector
    mov dword [rdi + 20], 1         ; FaultFlags
    mov dword [rdi + 8], 0xFFFFFFFE ; Early-fault substage
    inc dword [rdi + 12]            ; Sequence
    mov rdx, [rsp + 8]
    mov [rdi + 32], rdx             ; FaultErrorCode
    mov rdx, [rsp + 16]
    mov [rdi + 40], rdx             ; FaultRip
    xor edx, edx
    cmp dword [rsp], 14
    jne .bm1_early_no_page_fault
    mov rdx, cr2
.bm1_early_no_page_fault:
    mov [rdi + 48], rdx             ; FaultCr2
    mov rdx, cr3
    mov [rdi + 56], rdx             ; FaultCr3
    lea rdx, [rsp + 40]
    mov [rdi + 64], rdx             ; Interrupted FaultRsp
    mov rdx, [rsp + 32]
    mov [rdi + 72], rdx             ; FaultRflags
    mov dx, 0x3F8
    mov al, 'B'
    out dx, al
    mov al, 'M'
    out dx, al
    mov al, '1'
    out dx, al
    mov al, 'E'
    out dx, al
    mov al, ':'
    out dx, al
    mov al, 'V'
    out dx, al
    mov al, '='
    out dx, al
    mov ecx, [rdi + 16]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'R'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 40]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'E'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 32]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'C'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 48]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'P'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 56]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'S'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 64]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'F'
    out dx, al
    mov al, '='
    out dx, al
    mov rcx, [rdi + 72]
    call bm1_early_serial_hex64
    mov al, ':'
    out dx, al
    mov al, 'B'
    out dx, al
    mov al, '='
    out dx, al
    xor ecx, ecx
    mov ecx, [rdi + 4]
    call bm1_early_serial_hex64
    mov al, 0x0A
    out dx, al
.bm1_early_halt:
    hlt
    jmp .bm1_early_halt

bm1_early_serial_hex64:
    mov r8, rcx
    mov ecx, 16
.bm1_early_serial_hex_loop:
    mov rax, r8
    shr rax, 60
    and al, 0x0F
    cmp al, 9
    jbe .bm1_early_serial_decimal
    add al, 'A' - 10
    jmp .bm1_early_serial_emit
.bm1_early_serial_decimal:
    add al, '0'
.bm1_early_serial_emit:
    out dx, al
    shl r8, 4
    dec ecx
    jnz .bm1_early_serial_hex_loop
    ret
%endif

global Nop
Nop:
    nop
    ret

; Return the caller's RSP before the CALL instruction.
global ReadRSP
ReadRSP:
    lea rax, [rsp + 8]
    ret

; Return the caller's return address. This is a cheap code-site breadcrumb.
global ReadCallSite
ReadCallSite:
    mov rax, [rsp]
    ret

global Rdtsc
Rdtsc:
    rdtsc
    shl rdx, 32
    or rax, rdx
    ret

global ReadCR0
ReadCR0:
    mov rax, cr0
    ret

global ReadCR2
ReadCR2:
    mov rax, cr2
    ret

global ReadCR3
ReadCR3:
    mov rax, cr3
    ret

global ReadCR4
ReadCR4:
    mov rax, cr4
    ret

global WriteCR3
WriteCR3:
    mov cr3, rcx
    ret

global Load_TR
Load_TR:
    mov ax, cx
    ltr ax
    ret

global Read_TR
Read_TR:
    str ax
    movzx eax, ax
    ret

global Invlpg
Invlpg:
    invlpg [rcx]
    ret

; Port IO
; Signatures in C#: Out8(ushort port, byte value), etc.
; Windows x64 ABI: RCX=port, RDX=value
; IMPORTANT: Must save RDX before clobbering it with the port!

global Out8
Out8:
    ; RCX = port, RDX = value
    mov eax, edx    ; Save value to EAX FIRST (before we clobber DX)
    mov dx, cx      ; Now move port to DX
    out dx, al      ; Output AL (value) to port DX
    ret

global In8
In8:
    ; RCX = port, returns byte in AL (zero-extended to EAX)
    mov dx, cx
    xor eax, eax
    in al, dx
    ret

global Out16
Out16:
    ; RCX = port, RDX = value (16-bit)
    mov eax, edx    ; Save value to EAX FIRST
    mov dx, cx      ; Now move port to DX
    out dx, ax      ; Output AX (value) to port DX
    ret

global In16
In16:
    ; RCX = port, returns word in AX (zero-extended to EAX)
    mov dx, cx
    xor eax, eax
    in ax, dx
    ret

global Out32
Out32:
    ; RCX = port, RDX = value (32-bit)
    mov eax, edx    ; Save value to EAX FIRST
    mov dx, cx      ; Now move port to DX
    out dx, eax     ; Output EAX (value) to port DX
    ret

global In32
In32:
    ; RCX = port, returns dword in EAX
    mov dx, cx
    in eax, dx
    ret

; rep helpers
; Stosb(void* p, byte value, ulong count) => RCX=p, RDX=value, R8=count

global Stosb
Stosb:
    push rdi
    cld
    mov rdi, rcx
    mov al, dl
    mov rcx, r8
    rep stosb
    pop rdi
    ret

; Stosd(void* p, uint value, ulong count) => RCX=p, EDX=value, R8=count

global Stosd
Stosd:
    push rdi
    cld
    mov rdi, rcx
    mov eax, edx
    mov rcx, r8
    rep stosd
    pop rdi
    ret

; Movsb(void* dest, void* source, ulong count) => RCX=dest, RDX=src, R8=count

global Movsb
Movsb:
    push rdi
    push rsi
    cld
    mov rdi, rcx
    mov rsi, rdx
    mov rcx, r8
    rep movsb
    pop rsi
    pop rdi
    ret

; Movsd(uint* dest, uint* source, ulong count) => RCX=dest, RDX=src, R8=count

global Movsd
Movsd:
    push rdi
    push rsi
    cld
    mov rdi, rcx
    mov rsi, rdx
    mov rcx, r8
    rep movsd
    pop rsi
    pop rdi
    ret

; Descriptor table loaders. Expect pointer refs passed by ref in C#.

global Load_GDT
Load_GDT:
    lgdt [rcx]
    ret

; Reload segment registers after GDT change
; This is REQUIRED after loading a new GDT to actually use the new selectors
; Windows x64 ABI: no parameters
; Uses CS=0x08 (kernel code), DS/ES/SS=0x10 (kernel data)
global Reload_Segments
Reload_Segments:
    ; Reload data segment registers immediately
    mov ax, 0x10            ; Kernel data selector
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov fs, ax
    mov gs, ax
    
    ; Reload CS via far return
    ; Push new CS and return address, then do retfq
    pop rax                 ; Get return address
    push qword 0x08         ; Push new CS (kernel code selector)
    push rax                ; Push return address
    retfq                   ; Far return - loads CS from stack

; Windows x64 arguments: RCX=RIP, RDX=CS, R8=RFLAGS, R9=RSP,
; [RSP+28h]=SS.  The iretq frame is the only path into CPL3.
global iret_to_user
iret_to_user:
    mov r10, [rsp + 28h]
    cli
    push r10
    push r9
    push r8
    push rdx
    push rcx
    iretq

; Tiny freestanding native payloads used only by the Phase 13 diagnostic.
; They make no managed/runtime/libc calls and use the one int 0x80 ABI.
global GetR3PayloadStart
GetR3PayloadStart:
    lea rax, [rel R3PayloadStart]
    ret
global GetR3PayloadSize
GetR3PayloadSize:
    mov eax, R3PayloadEnd - R3PayloadStart
    ret
global GetR3DirectPayloadStart
GetR3DirectPayloadStart:
    lea rax, [rel R3DirectPayloadStart]
    ret
global GetR3DirectPayloadSize
GetR3DirectPayloadSize:
    mov eax, R3DirectPayloadEnd - R3DirectPayloadStart
    ret
global GetR3InvalidPayloadStart
GetR3InvalidPayloadStart:
    lea rax, [rel R3InvalidPayloadStart]
    ret
global GetR3InvalidPayloadSize
GetR3InvalidPayloadSize:
    mov eax, R3InvalidPayloadEnd - R3InvalidPayloadStart
    ret
global GetR3InvalidServicePayloadStart
GetR3InvalidServicePayloadStart:
    lea rax, [rel R3InvalidServicePayloadStart]
    ret
global GetR3InvalidServicePayloadSize
GetR3InvalidServicePayloadSize:
    mov eax, R3InvalidServicePayloadEnd - R3InvalidServicePayloadStart
    ret
global GetR3FaultPayloadStart
GetR3FaultPayloadStart:
    lea rax, [rel R3FaultPayloadStart]
    ret
global GetR3FaultPayloadSize
GetR3FaultPayloadSize:
    mov eax, R3FaultPayloadEnd - R3FaultPayloadStart
    ret

; Direct diagnostic fixture continuation. The Phase 13 proof runs before the
; normal desktop loop, so it returns through the original kernel caller rather
; than preemptively resuming the bootstrap context.
section .data align=8
r3_resume_rsp: dq 0
align 8
exception_sequence_counter: dq 0
%ifdef UEFI_DIAGNOSTIC_BM1
align 8
bm1_early_record: dq 0
bm1_early_idtr: times 10 db 0

section .bss align=16
bm1_early_idt: resb 32 * 16
align 8
bm1_kernel_emergency_record: resb 144
%endif

section .text
global IncrementExceptionSequence
IncrementExceptionSequence:
    mov rax, 1
    lock xadd [rel exception_sequence_counter], rax
    inc rax
    ret

global GetR3ResumeStack
GetR3ResumeStack:
    mov rax, [rel r3_resume_rsp]
    ret

global GetR3ResumeStub
GetR3ResumeStub:
    lea rax, [rel Ring3ResumeStub]
    ret

global EnterR3AndReturn
EnterR3AndReturn:
    ; RCX = user RIP, RDX = user RSP, R8 = user RFLAGS.
    ; Preserve nonvolatile registers below the caller's return address.
    sub rsp, 80h
    mov [rsp + 00h], rbx
    mov [rsp + 08h], rbp
    mov [rsp + 10h], rsi
    mov [rsp + 18h], rdi
    mov [rsp + 20h], r12
    mov [rsp + 28h], r13
    mov [rsp + 30h], r14
    mov [rsp + 38h], r15
    lea rax, [rsp + 80h]
    mov [rel r3_resume_rsp], rax

    cli
    push qword 0x23
    push rdx
    push r8
    push qword 0x1B
    push rcx
    iretq

global Ring3ResumeStub
Ring3ResumeStub:
    ; RSP points at the caller's original return address.
    mov rbx, [rsp - 80h]
    mov rbp, [rsp - 78h]
    mov rsi, [rsp - 70h]
    mov rdi, [rsp - 68h]
    mov r12, [rsp - 60h]
    mov r13, [rsp - 58h]
    mov r14, [rsp - 50h]
    mov r15, [rsp - 48h]
    ret

%define R3_USER_CODE 0x0000400000000000
%define R3_USER_DATA (R3_USER_CODE + 0x2000)
%define R3_SERVICE_REQUEST_SIZE 32
%define R3_SYSTEM_INFO_SIZE 128
%define R3_CONTEXT_SENTINEL 0x142E5A91C0DE4711

R3PayloadStart:
    mov r12, R3_CONTEXT_SENTINEL
    mov rdi, R3_USER_DATA + 0x300
    mov rax, 0xA15A15A15A15A15
    mov [rdi], rax              ; process-private isolation sentinel
    mov ecx, 0x01000000         ; deterministic preemption workload
.preempt_loop:
    dec ecx
    jnz .preempt_loop
    mov rax, qword R3_CONTEXT_SENTINEL
    cmp r12, rax
    jnz .success_fail
    mov eax, 1                  ; Ping, also checks the sentinel in r12
    int 0x80
    cmp eax, 1                  ; ABI version 1
    jnz .success_fail
    mov rdi, R3_USER_DATA
    mov dword [rdi + 0], 1      ; wire structure version
    mov dword [rdi + 4], 3      ; System Information service
    mov dword [rdi + 8], 1      ; GetSnapshot operation
    mov dword [rdi + 12], R3_SERVICE_REQUEST_SIZE
    mov rax, qword (R3_USER_DATA + 0x100)
    mov [rdi + 16], rax
    mov dword [rdi + 24], R3_SYSTEM_INFO_SIZE
    mov dword [rdi + 28], 0
    mov eax, 5                  ; ServiceRequest
    mov rsi, R3_SERVICE_REQUEST_SIZE
    int 0x80
    test eax, eax
    jnz .success_fail
    mov rdi, qword (R3_USER_DATA + 0x100)
    cmp dword [rdi + 0], 1      ; ABI response version
    jnz .success_fail
    cmp dword [rdi + 4], R3_SYSTEM_INFO_SIZE
    jnz .success_fail
    mov rax, [rdi + 16]         ; memory size
    mov rdx, [rdi + 24]         ; memory in use
    cmp rdx, rax
    ja .success_fail
    mov rax, qword R3_CONTEXT_SENTINEL
    cmp r12, rax
    jnz .success_fail
    mov eax, 2                  ; Exit(0)
    xor edi, edi
    int 0x80
    ud2
.success_fail:
    mov eax, 2
    mov edi, 1
    int 0x80
    ud2
R3PayloadEnd:

R3DirectPayloadStart:
    mov eax, 1                  ; Phase 13 Ping
    int 0x80
    cmp eax, 1
    jnz .direct_fail
    mov eax, 2                  ; Phase 13 Exit(0)
    xor edi, edi
    int 0x80
    ud2
.direct_fail:
    mov eax, 2
    mov edi, 1
    int 0x80
    ud2
R3DirectPayloadEnd:

R3InvalidPayloadStart:
    mov eax, 3                  ; ValidateRead(null, 1)
    xor edi, edi
    mov esi, 1
    int 0x80
    mov eax, 3                  ; ValidateRead(kernel pointer, 1)
    mov rax, 0xFFFF800000000000
    mov rdi, rax
    mov esi, 1
    int 0x80
    mov eax, 3                  ; ValidateRead(code end, 2)
    mov rdi, R3_USER_CODE + 0xFFF
    mov esi, 2
    int 0x80
    mov eax, 3                  ; ValidateRead(overflow, 0x100)
    mov rax, 0x7FFFFFFFFFFFFFF0
    mov rdi, rax
    mov rsi, 0x100
    int 0x80
    mov eax, 3                  ; ValidateRead(over maximum)
    mov rdi, R3_USER_CODE
    mov rsi, 0x10001
    int 0x80
    mov eax, 4                  ; ValidateWrite(read-only code, 1)
    mov rdi, R3_USER_CODE
    mov esi, 1
    int 0x80
    mov eax, 99                 ; invalid operation
    int 0x80
    mov eax, 2                  ; Exit(0)
    xor edi, edi
    int 0x80
    ud2
R3InvalidPayloadEnd:

R3InvalidServicePayloadStart:
    ; Null request pointer.
    mov eax, 5
    xor edi, edi
    mov esi, R3_SERVICE_REQUEST_SIZE
    int 0x80
    ; Kernel request pointer.
    mov eax, 5
    mov rax, 0xFFFF800000000000
    mov rdi, rax
    mov esi, R3_SERVICE_REQUEST_SIZE
    int 0x80
    ; A request that crosses the one-page user data mapping.
    mov eax, 5
    mov rdi, R3_USER_DATA + 0xFF0
    mov esi, R3_SERVICE_REQUEST_SIZE
    int 0x80
    ; Oversized request length is rejected before copy-in.
    mov eax, 5
    mov rdi, R3_USER_DATA
    mov esi, 0x10000
    int 0x80
    ; Build a valid request with a null response buffer.
    mov rdi, R3_USER_DATA
    mov dword [rdi + 0], 1
    mov dword [rdi + 4], 3
    mov dword [rdi + 8], 1
    mov dword [rdi + 12], R3_SERVICE_REQUEST_SIZE
    mov qword [rdi + 16], 0
    mov dword [rdi + 24], R3_SYSTEM_INFO_SIZE
    mov dword [rdi + 28], 0
    mov eax, 5
    mov esi, R3_SERVICE_REQUEST_SIZE
    int 0x80
    ; Too-small response buffer.
    mov rax, qword (R3_USER_DATA + 0x100)
    mov [rdi + 16], rax
    mov dword [rdi + 24], 8
    mov eax, 5
    int 0x80
    ; Read-only response page.
    mov rax, qword R3_USER_CODE
    mov [rdi + 16], rax
    mov dword [rdi + 24], R3_SYSTEM_INFO_SIZE
    mov eax, 5
    int 0x80
    ; Overflowed/non-user response range.
    mov rax, 0x00007FFFFFFFFFF0
    mov [rdi + 16], rax
    mov dword [rdi + 24], R3_SYSTEM_INFO_SIZE
    mov eax, 5
    int 0x80
    mov eax, 2
    xor edi, edi
    int 0x80
    ud2
R3InvalidServicePayloadEnd:

R3FaultPayloadStart:
    mov rax, 0x00007FFF00010000 ; one byte above the mapped user stack
    mov rax, [rax]
    ud2
R3FaultPayloadEnd:

global Load_IDT
Load_IDT:
    lidt [rcx]
    ret

global Read_IDT
Read_IDT:
    sidt [rcx]
    ret

global Read_GDT
Read_GDT:
    sgdt [rcx]
    ret

; ==========================================================
; IDT + Interrupt stubs (minimal)
;
; C# side exports: IDT.intr_handler(int irq, IDTStackGeneric* stack)
; We dispatch with Windows x64 ABI:
;   RCX = irq (vector number)
;   RDX = pointer to a stack struct compatible with IDTStackGeneric
;
; This implementation is intentionally simple:
; - It always presents an errorCode slot (0) to managed code.
; - It saves general purpose registers in the order expected by IDT.RegistersStack.
; - It passes the address of the saved register block as `stack`.
;
; IMPORTANT: This assumes the CPU pushed an interrupt-return frame (RIP,CS,RFLAGS,RSP,SS)
; and we do not modify it except via the managed handler editing values in memory.
;
; This is enough to avoid triple faults and to allow IRQ0 to be handled.
; ==========================================================

extern intr_handler

%macro PUSH_GPRS 0
    ; Order must match IDT.RegistersStack: rax rcx rdx rbx rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15
    ; CRITICAL: Must save RBP! The interrupted code might be using it as frame pointer.
    push rax
    push rcx
    push rdx
    push rbx
    push rbp        ; Added RBP - was missing!
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
%endmacro

%macro POP_GPRS 0
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp         ; Added RBP - was missing!
    pop rbx
    pop rdx
    pop rcx
    pop rax
%endmacro

; A common ISR entry used by all vectors.
; On entry: the per-vector stub has reserved a native-only vector slot at
; [RSP] without clobbering any interrupted register.
;
; IDTStackGeneric layout in C# (with one native-only vector slot):
;   struct IDTStackGeneric {
;       RegistersStack rs;        // 15 * 8 = 120 bytes (rax, rcx, rdx, rbx, rbp, rsi, rdi, r8-r15)
;       ulong errorCode;          // 8 bytes
;       ulong vectorSlot;         // native-only, not part of the C# struct
;       InterruptReturnStack irs; // superset: rip, cs, rflags; rsp/ss are
;                                  // pushed only on privilege transition or IST
;   }
;
; So we need to push GPRs FIRST (so they're at lowest address), then error code.
; The CPU already pushed the interrupt return frame.
;
global isr_common
isr_common:
    ; Push dummy error code FIRST (it comes AFTER RegistersStack in memory, but we push it first
    ; because stack grows down, so it ends up at higher address)
    ; Actually no - we need the MEMORY LAYOUT to match the struct.
    ; Stack grows DOWN, so what we push LAST is at the LOWEST address.
; C# struct has RegistersStack at offset 0 (lowest), errorCode at offset 120.
; The native-only vector slot is at offset 128. With no CPU error code the
; return frame starts at 136; with an error code, the code is at 136 and the
; return frame starts at 144.
;
    ; We need to build the struct so that when we pass RSP to managed code:
    ;   [RSP+0..119] = RegistersStack (15 regs)
    ;   [RSP+120] = errorCode
;   [RSP+128] = native-only vector slot
;   [RSP+136..175] = InterruptReturnStack for no-error vectors
;   [RSP+136] = CPU error code; [RSP+144..183] = return frame with error
    ;
; The CPU return frame follows the native vector slot. For a same-CPL gate
; without IST it contains RIP/CS/RFLAGS; a privilege transition or IST also
; pushes the old RSP/SS. Error-code exceptions place the CPU error code before
; RIP. The common stub's synthetic error slot and native vector slot are
; separate from the CPU frame.
    ;
; Final layout:
;   [RSP+0] = rax (first of RegistersStack)
    ;   ...
    ;   [RSP+112] = r15 (last of RegistersStack)  
    ;   [RSP+120] = errorCode
;   [RSP+128] = vectorSlot
;   no CPU error code: RIP +136, CS +144, RFLAGS +152,
;                      optional RSP +160, SS +168
;   CPU error code:    ERR +136, RIP +144, CS +152, RFLAGS +160,
;                      optional RSP +168, SS +176
    ;
    ; So we push errorCode first (goes above irs), then GPRs (go above errorCode)
; Total pushed by common: 1 (errorCode) + 15 (GPRs) = 128 bytes. The
; per-vector stub's native-only slot is already at the next qword.
    
    ; Now push in correct order to build IDTStackGeneric:
    ; First push dummy error code (will be at offset 120 relative to final RSP)
    push qword 0            ; errorCode placeholder
    
    ; Now push all GPRs in the order that puts rax at lowest address
    ; RegistersStack order: rax, rcx, rdx, rbx, rbp, rsi, rdi, r8-r15
    ; Push in REVERSE order so rax ends up at lowest address
    push r15
    push r14
    push r13
    push r12
    push r11
    push r10
    push r9
    push r8
    push rdi
    push rsi
    push rbp
    push rbx
    push rdx
    push rcx
    ; Save RAX last; the vector remains in the native-only slot.
    push rax

    ; Now RSP points to IDTStackGeneric:
    ;   [RSP+0] = rax ... [RSP+112] = r15 (RegistersStack, 120 bytes but r15 is last so +112)
    ; Wait, let me recalculate:
    ;   [RSP+0] = rax, [RSP+8] = rcx, ..., [RSP+112] = r15
    ;   [RSP+120] = errorCode
;   [RSP+128] = vectorSlot (native-only)
;   [RSP+136] = RIP (irs.rip from CPU)
    ;   ...
; That's 15 regs * 8 = 120 bytes for GPRs, + 8 for error code = 128 bytes,
; plus the native-only vector slot and CPU frame.
    
    ; Load vector number from the native-only slot.
    mov ecx, dword [rsp + 128]
    mov rdx, rsp            ; RDX = pointer to IDTStackGeneric (second param)

    ; Align the managed call independently of the interrupted RSP. Reserve
    ; shadow space plus a recovery slot below the saved register frame. A
    ; 0x20-byte allocation would place the recovery slot at [B] when B is
    ; already aligned, overwriting the saved RAX; 0x30 avoids that edge case.
    mov r11, rsp            ; struct base
    and rsp, ~0Fh
    sub rsp, 30h            ; MS x64 shadow space plus recovery slot
    mov [rsp + 20h], r11    ; recovery pointer, below the saved frame

    call intr_handler

    mov rax, [rsp + 20h]    ; Recover struct base
    add rsp, 30h
    mov rsp, rax

    ; A ring-0 return frame does not contain a hardware RSP/SS pair.  The
    ; managed scheduler nevertheless supplies one in its synthetic frame, so
    ; switch the stack explicitly and resume the selected kernel context.
    ; This is required before reclaiming a user process's RSP0 stack.
    mov r11, rsp
    mov rax, [r11 + 128]
    mov r10, 052494E473352304Ch
    cmp rax, r10
    jne .return_from_interrupt

    ; The managed scheduler passes the stable selected frame through the
    ; dummy error slot. This avoids copying it over the target's live caller
    ; stack when a saved ring-0 RSP lies inside the active IDT frame.
    mov r12, [r11 + 120]
    test qword [r12 + 144], 3
    jnz .switch_to_user_context
    mov r10, [r12 + 160]       ; selected kernel RSP
    mov rax, [r12 + 136]       ; selected RIP
    mov [r10 - 8], rax         ; scratch below the return address
    mov rax, [r12 + 152]       ; selected RFLAGS
    and rax, ~0200h            ; keep IRQs masked during the handoff
    push rax
    popfq
    mov rsp, r10
    mov rax, [r12 + 0]
    mov rcx, [r12 + 8]
    mov rdx, [r12 + 16]
    mov rbx, [r12 + 24]
    mov rbp, [r12 + 32]
    mov rsi, [r12 + 40]
    mov rdi, [r12 + 48]
    mov r8,  [r12 + 56]
    mov r9,  [r12 + 64]
    mov r10, [r12 + 72]
    mov r11, [r12 + 80]
    mov r13, [r12 + 96]
    mov r14, [r12 + 104]
    mov r15, [r12 + 112]
    mov r12, [r12 + 88]
    ; Every preemptible kernel frame reaches the scheduler with IF set.
    ; STI enables delivery after the following JMP, so no interrupt can
    ; observe the context-switch sequence half complete.
    sti
    jmp [rsp - 8]

.switch_to_user_context:
    ; Build the target privilege-return frame below the active native frame.
    ; The active frame is disposable; the selected descriptor remains stable
    ; and the user RSP is restored only by IRETQ.
    push qword [r12 + 168]      ; SS
    push qword [r12 + 160]      ; RSP
    push qword [r12 + 152]      ; RFLAGS
    push qword [r12 + 144]      ; CS
    push qword [r12 + 136]      ; RIP
    mov rax, [r12 + 0]
    mov rcx, [r12 + 8]
    mov rdx, [r12 + 16]
    mov rbx, [r12 + 24]
    mov rbp, [r12 + 32]
    mov rsi, [r12 + 40]
    mov rdi, [r12 + 48]
    mov r8,  [r12 + 56]
    mov r9,  [r12 + 64]
    mov r10, [r12 + 72]
    mov r11, [r12 + 80]
    mov r13, [r12 + 96]
    mov r14, [r12 + 104]
    mov r15, [r12 + 112]
    mov r12, [r12 + 88]
    iretq

.return_from_interrupt:
    ; Restore GPRs (in reverse order of how we pushed them)
    pop rax
    pop rcx
    pop rdx
    pop rbx
    pop rbp
    pop rsi
    pop rdi
    pop r8
    pop r9
    pop r10
    pop r11
    pop r12
    pop r13
    pop r14
    pop r15
    
    ; Pop error code and the native-only vector slot
    add rsp, 8
    add rsp, 8

    ; Now RSP points to interrupt return frame: RIP, CS, RFLAGS, RSP, SS
    iretq

; Generate stubs for 0..255. Record the vector in a native-only stack slot
; without clobbering any interrupted general-purpose register.
%macro DEFINE_ISR 1
global isr%1
isr%1:
    sub rsp, 8
    mov dword [rsp], %1
    mov dword [rsp + 4], 0
    jmp isr_common
%endmacro

%assign __i 0
%rep 256
    DEFINE_ISR __i
%assign __i __i+1
%endrep

; IDT entry builder
; rdi = idt base, esi = vector, rax = handler address
; Gate type: interrupt gate (0x8E), selector 0x08
%macro SET_IDT_ENTRY 0
    ; Compute &idt[vector] without using scale=16 (not supported in x86 addressing)
    mov r11, rsi
    shl r11, 4              ; *16
    add r11, rdi            ; base

    ; offset low
    mov word [r11 + 0], ax
    ; selector
    mov word [r11 + 2], 0x08
    ; reserved0
    mov byte [r11 + 4], 0
    ; type attributes
    mov byte [r11 + 5], 0x8E

    ; offset mid
    shr rax, 16
    mov word [r11 + 6], ax

    ; offset high
    shr rax, 16
    mov dword [r11 + 8], eax

    ; reserved1
    mov dword [r11 + 12], 0
%endmacro

; Replaces the previous stub.
; Signature: set_idt_entries(void* idt)
; Windows x64 ABI: RCX = idt pointer
global set_idt_entries
set_idt_entries:
    push rbx
    push rdi
    push rsi
    push r11

    mov rdi, rcx      ; idt base
    xor esi, esi      ; vector index

.fill_loop:
    lea rbx, [rel isr_table]
    mov rax, [rbx + rsi*8]
    SET_IDT_ENTRY

    inc esi
    cmp esi, 256
    jne .fill_loop

    pop r11
    pop rsi
    pop rdi
    pop rbx
    ret

; Jump table for ISR addresses
align 8
isr_table:
%assign __j 0
%rep 256
    dq isr%+__j
%assign __j __j+1
%endrep

; The following are currently stubbed as no-ops or trivial returns.
; They must be replaced with real implementations for a functional OS.

global enable_sse
enable_sse:
    ; enable SSE: set CR0/CR4 bits minimally
    mov rax, cr0
    and rax, 0xFFFFFFFFFFFFFFFB  ; clear EM
    or  rax, 0x2                 ; set MP
    mov cr0, rax
    mov rax, cr4
    or  rax, (1<<9) | (1<<10)    ; OSFXSR | OSXMMEXCPT
    mov cr4, rax
    ret

global vmware_send
vmware_send:
    xor eax, eax
    ret

global Rdmsr
Rdmsr:
    ; RCX = MSR index
    mov ecx, ecx
    rdmsr
    shl rdx, 32
    or rax, rdx
    ret

global Wrmsr
Wrmsr:
    ; RCX = MSR index, RDX = value
    mov r8, rdx          ; value
    mov ecx, ecx         ; index
    mov eax, r8d         ; low 32
    shr r8, 32
    mov edx, r8d         ; high 32
    wrmsr
    ret

; ----------------------------------------------------------
; Missing symbols required by managed code / runtime glue
; ----------------------------------------------------------

; Unsigned long conversion helper (stub)
; Signature expected by managed: mystrtoul(...)
; Provide a trivial implementation that returns 0.
global mystrtoul
mystrtoul:
    xor eax, eax
    ret

; LodePNG decode entrypoint (stub)
; int lodepng_decode_memory(...)
; Return nonzero to indicate failure (keeps callers from using output buffers).
global lodepng_decode_memory
lodepng_decode_memory:
    mov eax, 1
    ret

; PIO string ops for disk drivers
; Windows x64 ABI: RCX=port, RDX=data ptr, R8=count

global Insw
Insw:
    push rdi
    mov rdi, rdx
    mov rdx, rcx
    mov rcx, r8
    rep insw
    pop rdi
    ret

global Outsw
Outsw:
    push rsi
    mov rsi, rdx
    mov rdx, rcx
    mov rcx, r8
    rep outsw
    pop rsi
    ret

; Scheduler entrypoint used by ThreadPool (stub)
; Real implementation should switch to next thread context.
global Schedule_Next
Schedule_Next:
    ret
