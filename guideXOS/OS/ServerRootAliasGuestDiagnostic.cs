#if UEFI_DIAGNOSTIC_APP_RUNTIME
using guideXOS.DefaultApps;
using guideXOS.FS;
using guideXOS.GUI;

namespace guideXOS.OS {
    /// <summary>
    /// Opt-in guest proof for the Server root identity bridge. Every positive
    /// request enters through a genuine application shell service context;
    /// launches, windows, and mount references remain owned by production
    /// registries and factories.
    /// </summary>
    internal static class ServerRootAliasGuestDiagnostic {
        private const string FilesAppId = "gxos.builtin.files";
        private const string ServerFilesAppId = "gxos.builtin.fileexplorer";

        internal static bool Run() {
            FileSystem initialFileSystem =
                FileSystemMountLifetime.ActiveFileSystem;
            int initialActive = ApplicationInstanceRegistry.ActiveCount;
            int initialWindows = GetWindowCount();
            int initialStale = ApplicationInstanceRegistry.StaleOwnershipCount;
            int initialRootInstances =
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId);
            int initialMountLeases = GetActiveMountLeaseCount();
            int initialRequests = ApplicationServiceRegistry.ActiveRequestCount;
            ApplicationInstance requester = null;
            ApplicationServiceContext context = null;
            ApplicationServiceAccess access = null;
            ApplicationInstanceHandle repeatedFirst =
                ApplicationInstanceHandle.None;
            ApplicationInstanceHandle repeatedSecond =
                ApplicationInstanceHandle.None;
            bool positiveAliases = false;
            bool repeatedMultiInstance = false;
            bool negativeCases = false;
            bool setup = false;

            try {
                if (WindowManager.Windows == null || Desktop.Apps == null ||
                        initialFileSystem == null) {
                    Program.MarkUefiAppRuntime(
                        "SERVER_ROOT_DIAGNOSTIC_SETUP=FAIL;reason=runtime-unavailable");
                    return false;
                }

                LaunchRequest requesterRequest = LaunchRequest.ForAppId(
                    "gxos.builtin.calculator", null, null,
                    LaunchActivationIntent.Launch);
                LaunchResult requesterLaunch = null;
                bool requesterStarted = false;
                try {
                    requesterStarted = Desktop.LaunchApplication(
                        requesterRequest, out requesterLaunch) &&
                        requesterLaunch != null && requesterLaunch.Success &&
                        ApplicationInstanceRegistry.TryGet(
                            requesterLaunch.InstanceHandle, out requester);
                } finally {
                    if (requesterLaunch != null) requesterLaunch.Dispose();
                    if (requesterRequest != null) requesterRequest.Dispose();
                }
                ApplicationServiceResult contextResult = null;
                bool contextReady = requesterStarted && requester != null &&
                    ApplicationServiceRegistry.TryCreateContextAndAccess(
                        requester.Handle, out context, out access,
                        out contextResult) && context != null &&
                    access != null && access.Shell != null;
                if (contextResult != null) contextResult.Dispose();
                if (!contextReady) {
                    Program.MarkUefiAppRuntime(
                        "SERVER_ROOT_DIAGNOSTIC_SETUP=FAIL;reason=shell-context");
                    return false;
                }
                setup = true;

                int baselineActive = ApplicationInstanceRegistry.ActiveCount;
                int baselineWindows = GetWindowCount();
                int baselineStale = ApplicationInstanceRegistry.StaleOwnershipCount;
                int baselineRootInstances =
                    ApplicationInstanceRegistry.CountByDescriptor(FilesAppId);
                int baselineMountLeases = GetActiveMountLeaseCount();
                int baselineRequests = ApplicationServiceRegistry.ActiveRequestCount;

                string[] aliases = new string[] {
                    "gxos.shell.this-system", "This System", "Computer"
                };
                positiveAliases = baselineMountLeases >= 0;
                for (int i = 0; i < aliases.Length; i++) {
                    bool aliasResult = VerifySingleAlias(aliases[i], requester,
                        context, access, baselineActive, baselineWindows,
                        baselineStale, baselineRootInstances,
                        baselineMountLeases, baselineRequests);
                    if (!aliasResult) positiveAliases = false;
                }

                repeatedMultiInstance = VerifyRepeatedInstances(
                    requester, context, access, baselineActive,
                    baselineWindows, baselineStale, baselineRootInstances,
                    baselineMountLeases, baselineRequests,
                    out repeatedFirst, out repeatedSecond);
                negativeCases = VerifyNegativeCases(requester, context,
                    access, baselineActive, baselineWindows, baselineStale,
                    baselineRootInstances, baselineMountLeases,
                    baselineRequests);
            } catch {
                Program.MarkUefiAppRuntime(
                    "SERVER_ROOT_DIAGNOSTIC_EXCEPTION=1");
            } finally {
                CloseTrackedRoot(repeatedSecond);
                CloseTrackedRoot(repeatedFirst);
                if (requester != null &&
                        ApplicationInstanceRegistry.IsRegisteredInstance(requester)) {
                    ApplicationInstanceRegistry.TryTerminate(requester,
                        "Server root guest diagnostic cleanup");
                }
                WindowManager.CleanupClosedWindows();
                if (context != null) context.Dispose();
            }

            bool cleanup = setup &&
                object.ReferenceEquals(
                    FileSystemMountLifetime.ActiveFileSystem,
                    initialFileSystem) &&
                ApplicationInstanceRegistry.ActiveCount == initialActive &&
                GetWindowCount() == initialWindows &&
                ApplicationInstanceRegistry.StaleOwnershipCount == initialStale &&
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId) ==
                    initialRootInstances &&
                GetActiveMountLeaseCount() == initialMountLeases &&
                ApplicationServiceRegistry.ActiveRequestCount == initialRequests;
            bool passed = setup && positiveAliases && repeatedMultiInstance &&
                negativeCases && cleanup;
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_POSITIVE_ALIASES=" +
                (positiveAliases ? "PASS" : "FAIL"));
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_MULTI_INSTANCE=" +
                (repeatedMultiInstance ? "PASS" : "FAIL"));
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_NEGATIVE_CASES=" +
                (negativeCases ? "PASS" : "FAIL"));
            Program.MarkUefiAppRuntime("SERVER_ROOT_CLEANUP=" +
                (cleanup ? "PASS" : "FAIL") + ";active=" +
                ApplicationInstanceRegistry.ActiveCount.ToString() +
                ";windows=" + GetWindowCount().ToString() +
                ";rootInstances=" +
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId).ToString() +
                ";mountLeases=" + GetActiveMountLeaseCount().ToString() +
                ";requests=" +
                ApplicationServiceRegistry.ActiveRequestCount.ToString() +
                ";stale=" +
                ApplicationInstanceRegistry.StaleOwnershipCount.ToString());
            Program.MarkUefiAppRuntime("SERVER_ROOT_DIAGNOSTIC=" +
                (passed ? "PASS" : "FAIL"));
            return passed;
        }

        private static bool VerifySingleAlias(string input,
                ApplicationInstance requester,
                ApplicationServiceContext context,
                ApplicationServiceAccess access, int baselineActive,
                int baselineWindows, int baselineStale,
                int baselineRootInstances, int baselineMountLeases,
                int baselineRequests) {
            bool adapterResolved = VerifyRootAliasAdapter(input);
            ApplicationShellResult result;
            ApplicationServiceResultCode resultCode;
            ApplicationInstance instance = null;
            ComputerFiles files = null;
            bool opened = SubmitShellRequest(requester, context, access,
                ApplicationShellOpenRequest.ForShellObject(input),
                out result, out resultCode);
            if (result != null && result.InstanceHandle.IsValid) {
                ApplicationInstanceRegistry.TryGet(result.InstanceHandle,
                    out instance);
            }
            bool registered = opened && adapterResolved && result != null &&
                result.ResultCode == ApplicationServiceResultCode.Success &&
                result.AppId == FilesAppId && result.AppId != ServerFilesAppId &&
                result.InstanceHandle.IsValid &&
                ApplicationInstanceRegistry.TryGet(result.InstanceHandle,
                    out instance) && instance != null &&
                instance.DescriptorId == FilesAppId &&
                instance.Policy == ApplicationInstancePolicy.MultiInstance &&
                instance.SourceShellObjectId == "gxos.shell.root" &&
                instance.LaunchRequestContext != null &&
                instance.LaunchRequestContext.ShellTargetValue == "/" &&
                instance.OwnedWindowCount == 1;
            if (registered) {
                files = instance.GetOwnedWindowAt(0) as ComputerFiles;
                registered = files != null && files.Visible &&
                    files.ApplicationInstanceHandle == instance.Handle &&
                    WindowManager.Windows.IndexOf(files) >= 0;
            }

            int entries = -1;
            ulong generation = 0;
            int leasesDuring = -1;
            bool enumerated = registered &&
                files.RunUefiServerRootEnumerationDiagnostic(out entries,
                    out generation, out leasesDuring);
            int currentLeases = GetActiveMountLeaseCount();
            bool mountHeld = enumerated && generation != 0 &&
                currentLeases == baselineMountLeases + 2 &&
                leasesDuring == currentLeases;
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_ALIAS_GUEST=input=" + input + ";service=" +
                resultCode.ToString() + ";app=" +
                (result == null ? "" : (result.AppId ?? "")) +
                ";instance=" + (instance == null ? "" :
                    instance.Handle.ToString()) + ";source=" +
                (instance == null ? "" :
                    (instance.SourceShellObjectId ?? "")) + ";path=" +
                (instance == null || instance.LaunchRequestContext == null ?
                    "" : (instance.LaunchRequestContext.ShellTargetValue ?? "")) +
                ";policy=" + (instance == null ? "" :
                    instance.Policy.ToString()) + ";window=" +
                (files == null ? "0" : files.OwnerId.ToString()) +
                ";adapter=" + (adapterResolved ? "PASS" : "FAIL") +
                ";entries=" + entries.ToString() + ";generation=" +
                generation.ToString() + ";leases=" + currentLeases.ToString() +
                ";result=" + (registered && mountHeld ? "PASS" : "FAIL"));

            bool closed = instance == null || CloseRootWindow(instance.Handle,
                files, baselineActive, baselineWindows, baselineStale,
                baselineRootInstances, baselineMountLeases, baselineRequests);
            bool passed = opened && registered && enumerated && mountHeld && closed;
            Program.MarkUefiAppRuntime("SERVER_ROOT_ALIAS_CLOSED=input=" +
                input + ";result=" + (closed ? "PASS" : "FAIL") +
                ";leases=" + GetActiveMountLeaseCount().ToString());
            return passed;
        }

        private static bool VerifyRootAliasAdapter(string input) {
            ShellObjectTarget target;
            LaunchRequest request;
            ShellObjectResolution resolution;
            LaunchResult failure;
            bool resolved = ModernShellAdapter.TryCreateLaunchRequest(input,
                out target, out request, out resolution, out failure);
            bool passed = resolved && target != null && request != null &&
                resolution != null && target.ShellObjectId == "gxos.shell.root" &&
                target.TargetKind == ApplicationShellTargetKind.FileSystem &&
                target.Operation == ApplicationShellOperation.OpenFolder &&
                target.CanonicalTarget == "/" &&
                target.DefaultHandlerAppId == FilesAppId &&
                request.TargetAppId == FilesAppId &&
                request.ShellTargetKind == ApplicationShellTargetKind.FileSystem &&
                request.ShellTargetValue == "/" &&
                resolution.Input == input && resolution.MatchedAlias == input &&
                resolution.ShellId == "gxos.shell.root";
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_ALIAS_ADAPTER=input=" + input + ";success=" +
                (resolved ? "1" : "0") + ";resolved=" +
                (target == null ? "" : (target.ShellObjectId ?? "")) +
                ";operation=" + (target == null ? "" :
                    target.Operation.ToString()) + ";path=" +
                (target == null ? "" : (target.CanonicalTarget ?? "")) +
                ";app=" + (target == null ? "" :
                    (target.DefaultHandlerAppId ?? "")) + ";matched=" +
                (resolution == null ? "" : (resolution.MatchedAlias ?? "")) +
                ";result=" + (passed ? "PASS" : "FAIL"));
            if (request != null) request.Dispose();
            return passed;
        }

        private static bool VerifyRepeatedInstances(
                ApplicationInstance requester, ApplicationServiceContext context,
                ApplicationServiceAccess access, int baselineActive,
                int baselineWindows, int baselineStale,
                int baselineRootInstances, int baselineMountLeases,
                int baselineRequests,
                out ApplicationInstanceHandle firstHandle,
                out ApplicationInstanceHandle secondHandle) {
            firstHandle = ApplicationInstanceHandle.None;
            secondHandle = ApplicationInstanceHandle.None;
            ApplicationInstance first = null;
            ApplicationInstance second = null;
            ComputerFiles firstWindow = null;
            ComputerFiles secondWindow = null;
            ApplicationShellResult firstResult = null;
            ApplicationShellResult secondResult = null;
            ApplicationServiceResultCode firstCode;
            ApplicationServiceResultCode secondCode;
            bool firstSubmitted = SubmitShellRequest(requester, context, access,
                ApplicationShellOpenRequest.ForShellObject("Computer"),
                out firstResult, out firstCode);
            if (firstResult != null && firstResult.InstanceHandle.IsValid) {
                firstHandle = firstResult.InstanceHandle;
                ApplicationInstanceRegistry.TryGet(firstHandle, out first);
            }
            bool firstOpened = firstSubmitted && TryGetFilesInstance(
                firstResult, out first, out firstWindow);

            bool secondSubmitted = SubmitShellRequest(requester, context, access,
                ApplicationShellOpenRequest.ForShellObject("Computer"),
                out secondResult, out secondCode);
            if (secondResult != null && secondResult.InstanceHandle.IsValid) {
                secondHandle = secondResult.InstanceHandle;
                ApplicationInstanceRegistry.TryGet(secondHandle, out second);
            }
            bool secondOpened = secondSubmitted && TryGetFilesInstance(
                secondResult, out second, out secondWindow);

            int duringLeases = GetActiveMountLeaseCount();
            bool distinct = firstOpened && secondOpened &&
                first.Handle != second.Handle && firstWindow != secondWindow &&
                first.Policy == ApplicationInstancePolicy.MultiInstance &&
                second.Policy == ApplicationInstancePolicy.MultiInstance &&
                firstWindow.ApplicationInstanceHandle == first.Handle &&
                secondWindow.ApplicationInstanceHandle == second.Handle &&
                first.OwnedWindowCount == 1 && second.OwnedWindowCount == 1 &&
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId) ==
                    baselineRootInstances + 2 &&
                WindowManager.Windows.IndexOf(firstWindow) >= 0 &&
                WindowManager.Windows.IndexOf(secondWindow) >= 0 &&
                duringLeases == baselineMountLeases + 4;
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_MULTI_OPEN=input=Computer;first=" +
                (first == null ? "" : first.Handle.ToString()) +
                ";second=" + (second == null ? "" :
                    second.Handle.ToString()) + ";firstCode=" +
                firstCode.ToString() + ";secondCode=" + secondCode.ToString() +
                ";leases=" +
                duringLeases.ToString() + ";result=" +
                (distinct ? "PASS" : "FAIL"));

            int firstEntries = -1;
            ulong firstGeneration = 0;
            int firstLeases = -1;
            bool firstEnumerated = distinct &&
                firstWindow.RunUefiServerRootEnumerationDiagnostic(
                    out firstEntries, out firstGeneration, out firstLeases);
            bool secondClosed = second == null || CloseRootWindow(
                second.Handle, secondWindow, baselineActive + 1,
                baselineWindows + 1, baselineStale,
                baselineRootInstances + 1, baselineMountLeases + 2,
                baselineRequests);
            bool firstSurvived = first != null &&
                ApplicationInstanceRegistry.TryGet(first.Handle,
                    out ApplicationInstance surviving) &&
                surviving == first && first.OwnedWindowCount == 1 &&
                firstWindow.ApplicationInstanceHandle == first.Handle &&
                firstWindow.Visible && WindowManager.Windows.IndexOf(firstWindow) >= 0 &&
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId) ==
                    baselineRootInstances + 1 &&
                GetActiveMountLeaseCount() == baselineMountLeases + 2 &&
                ApplicationInstanceRegistry.Activate(first.Handle).Success;
            bool firstStillEnumerable = firstSurvived &&
                firstWindow.RunUefiServerRootEnumerationDiagnostic(
                    out firstEntries, out firstGeneration, out firstLeases);
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_MULTI_CLOSE_SECOND=first=" +
                (first == null ? "" : first.Handle.ToString()) +
                ";firstEntries=" + firstEntries.ToString() +
                ";leases=" + GetActiveMountLeaseCount().ToString() +
                ";result=" + (secondClosed && firstStillEnumerable ?
                    "PASS" : "FAIL"));

            bool firstClosed = first == null || CloseRootWindow(first.Handle,
                firstWindow, baselineActive, baselineWindows, baselineStale,
                baselineRootInstances, baselineMountLeases, baselineRequests);
            bool passed = distinct && firstEnumerated && secondClosed &&
                firstStillEnumerable && firstClosed;
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_MULTI_CLOSE_FINAL=leases=" +
                GetActiveMountLeaseCount().ToString() + ";result=" +
                (firstClosed ? "PASS" : "FAIL"));
            return passed;
        }

        private static bool VerifyNegativeCases(
                ApplicationInstance requester, ApplicationServiceContext context,
                ApplicationServiceAccess access, int baselineActive,
                int baselineWindows, int baselineStale,
                int baselineRootInstances, int baselineMountLeases,
                int baselineRequests) {
            string[] unsupported = new string[] {
                "gxos.shell.documents", "Documents",
                "gxos.shell.pictures", "Pictures",
                "gxos.shell.music", "Music",
                "gxos.shell.network", "Network",
                "gxos.shell.settings", "Settings", "System Settings",
                "Display Options", "Display Settings",
                "gxos.shell.control-panel", "Control Panel",
                "gxos.shell.desktop", "Desktop", "gxos.shell.trash-open",
                "Trash"
            };
            bool passed = true;
            for (int i = 0; i < unsupported.Length; i++) {
                bool result = VerifyRejectedRequest(unsupported[i],
                    ApplicationShellOpenRequest.ForShellObject(unsupported[i]),
                    ApplicationServiceResultCode.UnsupportedTarget, requester,
                    context, access, baselineActive, baselineWindows,
                    baselineStale, baselineRootInstances, baselineMountLeases,
                    baselineRequests);
                if (!result) passed = false;
            }
            if (!VerifyRejectedRequest("unknown-shell-id",
                    ApplicationShellOpenRequest.ForShellObject(
                        "gxos.shell.not-registered"),
                    ApplicationServiceResultCode.NotFound, requester, context,
                    access, baselineActive, baselineWindows, baselineStale,
                    baselineRootInstances, baselineMountLeases, baselineRequests))
                passed = false;
            if (!VerifyRejectedRequest("case-sensitive-computer",
                    ApplicationShellOpenRequest.ForShellObject("computer"),
                    ApplicationServiceResultCode.NotFound, requester, context,
                    access, baselineActive, baselineWindows, baselineStale,
                    baselineRootInstances, baselineMountLeases, baselineRequests))
                passed = false;
            if (!VerifyRejectedRequest("server-fileexplorer-app-id",
                    ApplicationShellOpenRequest.ForApplicationId(ServerFilesAppId),
                    ApplicationServiceResultCode.NotFound, requester, context,
                    access, baselineActive, baselineWindows, baselineStale,
                    baselineRootInstances, baselineMountLeases, baselineRequests))
                passed = false;
            if (!VerifyRejectedRequest("server-root-documents-path",
                    ApplicationShellOpenRequest.ForShellFolder(
                        "gxos.shell.this-system", "/Documents"),
                    ApplicationServiceResultCode.InvalidRequest, requester,
                    context, access, baselineActive, baselineWindows,
                    baselineStale, baselineRootInstances, baselineMountLeases,
                    baselineRequests))
                passed = false;
            if (!VerifyMalformedAdapterResult("server-root-documents-path",
                    "gxos.shell.this-system", "/Documents", true))
                passed = false;
            if (!VerifyRejectedRequest("malformed-empty-shell-id",
                    ApplicationShellOpenRequest.ForShellObject(string.Empty),
                    ApplicationServiceResultCode.InvalidRequest, requester,
                    context, access, baselineActive, baselineWindows,
                    baselineStale, baselineRootInstances, baselineMountLeases,
                    baselineRequests))
                passed = false;
            if (!VerifyMalformedAdapterResult("malformed-empty-shell-id",
                    string.Empty, null, false))
                passed = false;
            Program.MarkUefiAppRuntime("SERVER_ROOT_NEGATIVE_MATRIX=" +
                (passed ? "PASS" : "FAIL"));
            return passed;
        }

        private static bool VerifyMalformedAdapterResult(string name,
                string shellObjectId, string canonicalFolderPath,
                bool folderRequest) {
            ShellObjectTarget target;
            LaunchRequest request;
            ShellObjectResolution resolution;
            LaunchResult failure;
            bool resolved;
            if (folderRequest) {
                resolved = ModernShellAdapter.TryCreateFolderLaunchRequest(
                    shellObjectId, canonicalFolderPath, out target,
                    out request, out resolution, out failure);
            } else {
                resolved = ModernShellAdapter.TryCreateLaunchRequest(
                    shellObjectId, out target, out request, out resolution,
                    out failure);
            }
            bool passed = !resolved && failure != null &&
                failure.ErrorCode == LaunchErrorCode.MalformedRequest;
            Program.MarkUefiAppRuntime(
                "SERVER_ROOT_MALFORMED_ADAPTER=name=" + name + ";code=" +
                (failure == null ? "none" : failure.ErrorCodeName) +
                ";result=" + (passed ? "PASS" : "FAIL"));
            if (request != null) request.Dispose();
            return passed;
        }

        private static bool VerifyRejectedRequest(string name,
                ApplicationShellOpenRequest request,
                ApplicationServiceResultCode expected,
                ApplicationInstance requester,
                ApplicationServiceContext context,
                ApplicationServiceAccess access, int baselineActive,
                int baselineWindows, int baselineStale,
                int baselineRootInstances, int baselineMountLeases,
                int baselineRequests) {
            FileSystem baselineFileSystem =
                FileSystemMountLifetime.ActiveFileSystem;
            ApplicationShellResult shellResult;
            ApplicationServiceResultCode actual;
            bool submitted = SubmitShellRequest(requester, context, access,
                request, out shellResult, out actual);
            bool noEffects = ApplicationInstanceRegistry.ActiveCount ==
                    baselineActive && GetWindowCount() == baselineWindows &&
                ApplicationInstanceRegistry.StaleOwnershipCount == baselineStale &&
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId) ==
                    baselineRootInstances &&
                GetActiveMountLeaseCount() == baselineMountLeases &&
                object.ReferenceEquals(
                    FileSystemMountLifetime.ActiveFileSystem,
                    baselineFileSystem) &&
                ApplicationServiceRegistry.ActiveRequestCount == baselineRequests;
            bool passed = submitted && shellResult == null && actual == expected &&
                noEffects;
            Program.MarkUefiAppRuntime("SERVER_ROOT_NEGATIVE=name=" + name +
                ";code=" + actual.ToString() + ";expected=" +
                expected.ToString() + ";noEffects=" +
                (noEffects ? "1" : "0") + ";result=" +
                (passed ? "PASS" : "FAIL"));
            return passed;
        }

        private static bool SubmitShellRequest(ApplicationInstance requester,
                ApplicationServiceContext context,
                ApplicationServiceAccess access,
                ApplicationShellOpenRequest request,
                out ApplicationShellResult shellResult,
                out ApplicationServiceResultCode resultCode) {
            shellResult = null;
            resultCode = ApplicationServiceResultCode.BackendFailure;
            if (requester == null || context == null || access == null ||
                    access.Shell == null || request == null) {
                if (request != null) request.Dispose();
                return false;
            }

            ApplicationLifecycleResult activation =
                ApplicationInstanceRegistry.Activate(requester.Handle);
            bool active = activation != null && activation.Success;
            if (activation != null) activation.Dispose();
            if (!active) {
                request.Dispose();
                return false;
            }

            ApplicationServiceResult<ApplicationServiceRequestHandle> begun =
                access.Shell.Begin(context, request);
            if (begun == null || !begun.Succeeded) {
                resultCode = begun == null ?
                    ApplicationServiceResultCode.BackendFailure : begun.Code;
                if (begun != null) begun.Dispose();
                return begun != null;
            }

            ApplicationServiceResult<ApplicationServiceRequestStatus<
                ApplicationShellResult>> observed = access.Shell.Observe(
                    context, begun.Value);
            if (observed != null && observed.Succeeded &&
                    observed.Value != null && !observed.Value.IsPending) {
                shellResult = observed.Value.Value;
                if (shellResult != null) resultCode = shellResult.ResultCode;
            } else if (observed != null) {
                resultCode = observed.Code;
            }
            if (observed != null) observed.Dispose();
            begun.Dispose();
            return observed != null;
        }

        private static bool TryGetFilesInstance(ApplicationShellResult result,
                out ApplicationInstance instance, out ComputerFiles files) {
            instance = null;
            files = null;
            if (result == null || result.ResultCode !=
                    ApplicationServiceResultCode.Success ||
                    result.AppId != FilesAppId ||
                    result.AppId == ServerFilesAppId ||
                    !result.InstanceHandle.IsValid ||
                    !ApplicationInstanceRegistry.TryGet(result.InstanceHandle,
                        out instance) || instance == null ||
                    instance.DescriptorId != FilesAppId ||
                    instance.Policy != ApplicationInstancePolicy.MultiInstance ||
                    instance.SourceShellObjectId != "gxos.shell.root" ||
                    instance.LaunchRequestContext == null ||
                    instance.LaunchRequestContext.ShellTargetValue != "/" ||
                    instance.OwnedWindowCount != 1) return false;
            files = instance.GetOwnedWindowAt(0) as ComputerFiles;
            return files != null && files.Visible &&
                files.ApplicationInstanceHandle == instance.Handle &&
                WindowManager.Windows.IndexOf(files) >= 0;
        }

        private static bool CloseRootWindow(ApplicationInstanceHandle handle,
                ComputerFiles window, int expectedActive,
                int expectedWindows, int expectedStale,
                int expectedRootInstances, int expectedMountLeases,
                int expectedRequests) {
            if (window != null && WindowManager.Windows != null &&
                    WindowManager.Windows.IndexOf(window) >= 0) {
                window.CloseForApplicationTermination();
                WindowManager.CleanupClosedWindows();
            } else if (handle.IsValid) {
                ApplicationInstanceRegistry.TryTerminate(handle,
                    "Server root diagnostic fallback cleanup");
                WindowManager.CleanupClosedWindows();
            }
            ApplicationInstance ignored;
            bool closed = !ApplicationInstanceRegistry.TryGet(handle,
                    out ignored) &&
                (window == null || window.IsDisposed) &&
                GetWindowCount() == expectedWindows &&
                ApplicationInstanceRegistry.ActiveCount == expectedActive &&
                ApplicationInstanceRegistry.CountByDescriptor(FilesAppId) ==
                    expectedRootInstances &&
                GetActiveMountLeaseCount() == expectedMountLeases &&
                ApplicationServiceRegistry.ActiveRequestCount == expectedRequests &&
                ApplicationInstanceRegistry.StaleOwnershipCount == expectedStale;
            return closed;
        }

        private static void CloseTrackedRoot(ApplicationInstanceHandle handle) {
            if (!handle.IsValid) return;
            ApplicationInstance instance;
            if (!ApplicationInstanceRegistry.TryGet(handle, out instance) ||
                    instance == null) return;
            ComputerFiles window = instance.OwnedWindowCount == 0 ? null :
                instance.GetOwnedWindowAt(0) as ComputerFiles;
            if (window != null) {
                window.CloseForApplicationTermination();
                WindowManager.CleanupClosedWindows();
            } else {
                ApplicationInstanceRegistry.TryTerminate(handle,
                    "Server root guest diagnostic cleanup");
            }
        }

        private static int GetActiveMountLeaseCount() {
            FileSystem active = FileSystemMountLifetime.ActiveFileSystem;
            return active == null ? -1 : active.MountLeaseCount;
        }

        private static int GetWindowCount() {
            return WindowManager.Windows == null ? -1 :
                WindowManager.Windows.Count;
        }
    }
}
#endif
