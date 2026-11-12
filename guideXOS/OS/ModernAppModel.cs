using System;
using System.Collections.Generic;
using guideXOS.FS;

namespace guideXOS.OS {
    /// <summary>
    /// Common application class.  This is deliberately narrower than the
    /// legacy AppKind enum: aliases, file associations, and shell targets are
    /// request/registry concepts rather than application identities.
    /// </summary>
    public enum ApplicationClass {
        Unknown,
        BuiltIn,
        Native,
        Managed,
        Composite,
        Gxm,
        Package,
        Service
    }

    public enum LaunchRequestTargetKind {
        Application,
        FileOpen,
        GxmDocument,
        ShellObject
    }

    public enum LaunchActivationIntent {
        PolicyDefault,
        Launch,
        ActivateExisting,
        NewInstance
    }

    public enum LaunchActivationState {
        None,
        Created,
        Activated,
        Failed
    }

    /// <summary>
    /// Stable error vocabulary from APP_MODEL_CONVERGENCE.md.  The enum is
    /// shared by resolution and backend adapters; UI presentation remains a
    /// compatibility concern.
    /// </summary>
    public enum LaunchErrorCode {
        Success,
        NotFound,
        AmbiguousTarget,
        UnsupportedTarget,
        MalformedRequest,
        ResourceUnavailable,
        PermissionDenied,
        InitializationFailed,
        ActivationFailed,
        AlreadyTerminated,
        BackendUnavailable
    }

    public enum ApplicationShellTargetKind {
        Virtual,
        FileSystem,
        SystemPanel,
        Action
    }

    public enum ApplicationShellOperation {
        LaunchApplication,
        OpenFolder,
        OpenDeviceVolume,
        ActivateSystemPanel,
        OpenVirtualObject,
        InvokeSystemAction
    }

    /// <summary>
    /// Start/taskbar/recent/document policy attached to a descriptor.  These
    /// values describe current C# behavior; they do not create a new lifecycle.
    /// </summary>
    public sealed class ApplicationShellPolicy {
        public bool ShowInStartMenu { get; private set; }
        public bool ShowInTaskbar { get; private set; }
        public bool RecordRecentPrograms { get; private set; }
        public bool AcceptsDocumentTargets { get; private set; }
        public bool AcceptsFolderTargets { get; private set; }
        public ApplicationInstancePolicy InstancePolicy { get; private set; }
        public bool CloseWhenLastWindowClosed { get; private set; }
        public bool AllowZeroWindows { get; private set; }

        public ApplicationShellPolicy(bool showInStartMenu,
                                      bool showInTaskbar,
                                      bool recordRecentPrograms,
                                      bool acceptsDocumentTargets,
                                      bool acceptsFolderTargets,
                                      ApplicationInstancePolicy instancePolicy =
                                          ApplicationInstancePolicy.MultiInstance,
                                      bool closeWhenLastWindowClosed = true,
                                      bool allowZeroWindows = false) {
            ShowInStartMenu = showInStartMenu;
            ShowInTaskbar = showInTaskbar;
            RecordRecentPrograms = recordRecentPrograms;
            AcceptsDocumentTargets = acceptsDocumentTargets;
            AcceptsFolderTargets = acceptsFolderTargets;
            InstancePolicy = instancePolicy;
            CloseWhenLastWindowClosed = closeWhenLastWindowClosed;
            AllowZeroWindows = allowZeroWindows;
        }
    }

    public sealed class ApplicationLaunchEntry {
        public string Architecture { get; private set; }
        public string EntryPoint { get; private set; }
        public string Abi { get; private set; }
        public string Runtime { get; private set; }

        public ApplicationLaunchEntry(string architecture, string entryPoint,
                                      string abi, string runtime) {
            Architecture = architecture;
            EntryPoint = entryPoint;
            Abi = abi;
            Runtime = runtime;
        }
    }

    /// <summary>
    /// Common association metadata.  The existing FileAssociationRegistry is
    /// still the source of truth; this is its typed projection.
    /// </summary>
    public sealed class ApplicationAssociation {
        public string Extension { get; private set; }
        public string ContentType { get; private set; }
        public string Description { get; private set; }
        public string Verb { get; private set; }
        public string HandlerAppId { get; private set; }
        public ApplicationClass HandlerClass { get; private set; }

        public ApplicationAssociation(string extension, string contentType,
                                      string description, string verb,
                                      string handlerAppId,
                                      ApplicationClass handlerClass) {
            Extension = extension;
            ContentType = contentType;
            Description = description;
            Verb = string.IsNullOrEmpty(verb) ? "open" : verb;
            HandlerAppId = handlerAppId;
            HandlerClass = handlerClass;
        }
    }

    /// <summary>
    /// Immutable semantic projection of an existing C# AppDescriptor.  The
    /// legacy Image is intentionally not carried here; ResourceKey is the
    /// renderer-neutral identity used by the common contract.
    /// </summary>
    public sealed class ApplicationDescriptor {
        private readonly string[] _aliases;
        private readonly string[] _capabilities;
        private readonly ApplicationAssociation[] _associations;
        private readonly ApplicationLaunchEntry[] _launchEntries;

        public string AppId { get; private set; }
        public string DisplayName { get; private set; }
        public string Version { get; private set; }
        public string ResourceKey { get; private set; }
        public ApplicationClass ApplicationClass { get; private set; }
        public ApplicationShellPolicy ShellPolicy { get; private set; }
        public int AliasCount { get { return _aliases.Length; } }
        public int CapabilityCount { get { return _capabilities.Length; } }
        public int AssociationCount { get { return _associations.Length; } }
        public int LaunchEntryCount { get { return _launchEntries.Length; } }

        // Public snapshots are copies.  Shell/runtime hot paths use the
        // count/getter methods below and therefore do not allocate.
        public string[] Aliases { get { return CopyStrings(_aliases); } }
        public string[] Capabilities { get { return CopyStrings(_capabilities); } }
        public ApplicationAssociation[] Associations {
            get { return CopyAssociations(_associations); }
        }
        public ApplicationLaunchEntry[] LaunchEntries {
            get { return CopyLaunchEntries(_launchEntries); }
        }

        internal ApplicationDescriptor(string appId, string displayName,
                                       string version, string resourceKey,
                                       ApplicationClass applicationClass,
                                       string[] aliases, string[] capabilities,
                                       ApplicationAssociation[] associations,
                                       ApplicationLaunchEntry[] launchEntries,
                                       ApplicationShellPolicy shellPolicy) {
            AppId = appId;
            DisplayName = displayName;
            Version = version;
            ResourceKey = resourceKey;
            ApplicationClass = applicationClass;
            _aliases = CloneStrings(aliases);
            _capabilities = CloneStrings(capabilities);
            _associations = CloneAssociations(associations);
            _launchEntries = CloneLaunchEntries(launchEntries);
            ShellPolicy = shellPolicy;
        }

        public string GetAlias(int index) {
            return index >= 0 && index < _aliases.Length ? _aliases[index] : null;
        }

        public string GetCapability(int index) {
            return index >= 0 && index < _capabilities.Length
                ? _capabilities[index] : null;
        }

        public ApplicationAssociation GetAssociation(int index) {
            return index >= 0 && index < _associations.Length
                ? _associations[index] : null;
        }

        public ApplicationLaunchEntry GetLaunchEntry(int index) {
            return index >= 0 && index < _launchEntries.Length
                ? _launchEntries[index] : null;
        }

        private static string[] CloneStrings(string[] values) {
            if (values == null || values.Length == 0) return new string[0];
            string[] copy = new string[values.Length];
            for (int i = 0; i < values.Length; i++) copy[i] = values[i];
            return copy;
        }

        private static string[] CopyStrings(string[] values) {
            return CloneStrings(values);
        }

        private static ApplicationAssociation[] CloneAssociations(
            ApplicationAssociation[] values) {
            if (values == null || values.Length == 0)
                return new ApplicationAssociation[0];
            ApplicationAssociation[] copy = new ApplicationAssociation[values.Length];
            for (int i = 0; i < values.Length; i++) copy[i] = values[i];
            return copy;
        }

        private static ApplicationAssociation[] CopyAssociations(
            ApplicationAssociation[] values) {
            return CloneAssociations(values);
        }

        private static ApplicationLaunchEntry[] CloneLaunchEntries(
            ApplicationLaunchEntry[] values) {
            if (values == null || values.Length == 0)
                return new ApplicationLaunchEntry[0];
            ApplicationLaunchEntry[] copy = new ApplicationLaunchEntry[values.Length];
            for (int i = 0; i < values.Length; i++) copy[i] = values[i];
            return copy;
        }

        private static ApplicationLaunchEntry[] CopyLaunchEntries(
            ApplicationLaunchEntry[] values) {
            return CloneLaunchEntries(values);
        }
    }

    /// <summary>
    /// UI-independent launch request.  The request has bounded text and
    /// argument storage and has no reference to Window, framebuffer, or shell
    /// controls.
    /// </summary>
    public sealed class LaunchRequest {
        public const int MaxArguments = 16;
        public const int MaxTextLength = 1024;

        private readonly string[] _arguments;
        private FileSystemMountLease _fileSystemMountLease;
        private bool _disposed;

        public string TargetAppId { get; private set; }
        public string TargetNameOrAlias { get; private set; }
        public string Document { get; private set; }
        public string Verb { get; private set; }
        public string SourceShellObjectId { get; private set; }
        public LaunchRequestTargetKind TargetKind { get; private set; }
        public string TargetKindName { get { return TargetKindNameOf(TargetKind); } }
        public ApplicationShellTargetKind ShellTargetKind { get; private set; }
        public string ShellTargetValue { get; private set; }
        public LaunchActivationIntent ActivationIntent { get; private set; }
        public string ActivationIntentName {
            get { return ActivationIntentNameOf(ActivationIntent); }
        }
        public bool IsValid { get; private set; }
        public string ValidationError { get; private set; }
        public int ArgumentCount { get { return _arguments.Length; } }
        public string[] Arguments { get { return CopyStrings(_arguments); } }

        public string GetArgument(int index) {
            return index >= 0 && index < _arguments.Length ? _arguments[index] : null;
        }

        public LaunchRequest(string targetAppId, string targetNameOrAlias,
                             string[] arguments, string document, string verb,
                             string sourceShellObjectId,
                             LaunchRequestTargetKind targetKind,
                             ApplicationShellTargetKind shellTargetKind,
                             string shellTargetValue,
                             LaunchActivationIntent activationIntent) {
            TargetAppId = targetAppId;
            TargetNameOrAlias = targetNameOrAlias;
            Document = document;
            Verb = string.IsNullOrEmpty(verb) ? "open" : verb;
            SourceShellObjectId = sourceShellObjectId;
            TargetKind = targetKind;
            ShellTargetKind = shellTargetKind;
            ShellTargetValue = shellTargetValue;
            ActivationIntent = activationIntent;
            _arguments = CloneStrings(arguments);
            IsValid = Validate(out string error);
            ValidationError = error;
        }

        internal FileSystemMountLease FileSystemMountLease {
            get { return _fileSystemMountLease; }
        }

        internal bool AttachFileSystemMountLease(
                FileSystemMountLease lease) {
            if (_disposed || lease == null || !lease.IsValid ||
                    _fileSystemMountLease != null) return false;
            _fileSystemMountLease = lease;
            return true;
        }

        internal FileSystemMountLease TakeFileSystemMountLease() {
            if (_disposed) return null;
            FileSystemMountLease lease = _fileSystemMountLease;
            _fileSystemMountLease = null;
            return lease;
        }

        public static LaunchRequest ForName(string name) {
            return new LaunchRequest(null, name, null, null, "open", null,
                LaunchRequestTargetKind.Application,
                ApplicationShellTargetKind.Virtual, null,
                LaunchActivationIntent.PolicyDefault);
        }

        public static LaunchRequest ForAppId(string appId, string[] arguments,
                                            string document,
                                            LaunchActivationIntent intent) {
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            uint previousCreationSite = Allocator.CurrentDiagnosticManagedCreationSite;
            Allocator.CurrentDiagnosticManagedCreationSite = Allocator.R13SiteLaunchRequest;
#endif
            LaunchRequest request = new LaunchRequest(appId, null, arguments,
                document, "open", null,
                LaunchRequestTargetKind.Application,
                ApplicationShellTargetKind.Virtual, null, intent);
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            Allocator.RecordDiagnosticManagedCreationSite((IntPtr)request,
                Allocator.R13SiteLaunchRequest);
#endif
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            Allocator.CurrentDiagnosticManagedCreationSite = previousCreationSite;
#endif
            return request;
        }

        public static LaunchRequest ForFile(string appId, string document,
                                            string[] arguments, string verb,
                                            string sourceShellObjectId,
                                            bool gxm,
                                            LaunchActivationIntent intent) {
            return new LaunchRequest(appId, null, arguments, document, verb,
                sourceShellObjectId,
                gxm ? LaunchRequestTargetKind.GxmDocument : LaunchRequestTargetKind.FileOpen,
                ApplicationShellTargetKind.FileSystem, document, intent);
        }

        public static LaunchRequest ForShellObject(string shellObjectId,
                                                   string targetAppId,
                                                   string targetNameOrAlias,
                                                   ApplicationShellTargetKind targetKind,
                                                   string targetValue,
                                                   LaunchActivationIntent intent) {
            return ForShellObject(shellObjectId, targetAppId, targetNameOrAlias,
                targetKind, targetValue, null, intent);
        }

        public static LaunchRequest ForShellObject(string shellObjectId,
                                                   string targetAppId,
                                                   string targetNameOrAlias,
                                                   ApplicationShellTargetKind targetKind,
                                                   string targetValue,
                                                   string[] arguments,
                                                   LaunchActivationIntent intent) {
            return new LaunchRequest(targetAppId, targetNameOrAlias, arguments, null,
                "open", shellObjectId, LaunchRequestTargetKind.ShellObject,
                targetKind, targetValue, intent);
        }

        private bool Validate(out string error) {
            error = null;
            if (!ValidText(TargetAppId) || !ValidText(TargetNameOrAlias) ||
                !ValidText(Document) || !ValidText(Verb) ||
                !ValidText(SourceShellObjectId) || !ValidText(ShellTargetValue)) {
                error = "Launch request text exceeds bound";
                return false;
            }
            if (_arguments.Length > MaxArguments) {
                error = "Launch request argument count exceeds bound";
                return false;
            }
            for (int i = 0; i < _arguments.Length; i++) {
                if (!ValidText(_arguments[i])) {
                    error = "Launch request argument exceeds bound";
                    return false;
                }
            }

            if (TargetKind == LaunchRequestTargetKind.Application) {
                if (string.IsNullOrEmpty(TargetAppId) &&
                    string.IsNullOrEmpty(TargetNameOrAlias)) {
                    error = "Application target is missing";
                    return false;
                }
            } else if (TargetKind == LaunchRequestTargetKind.FileOpen ||
                       TargetKind == LaunchRequestTargetKind.GxmDocument) {
                if (string.IsNullOrEmpty(Document)) {
                    error = "Document target is missing";
                    return false;
                }
            } else if (TargetKind == LaunchRequestTargetKind.ShellObject) {
                if (string.IsNullOrEmpty(SourceShellObjectId)) {
                    error = "Shell object source is missing";
                    return false;
                }
            }
            return true;
        }

        private static bool ValidText(string value) {
            return value == null || value.Length <= MaxTextLength;
        }

        private static string[] CloneStrings(string[] values) {
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            uint previousCreationSite = Allocator.CurrentDiagnosticManagedCreationSite;
            Allocator.CurrentDiagnosticManagedCreationSite =
                Allocator.R13SiteLaunchArguments;
#endif
            string[] copy = values == null || values.Length == 0
                ? new string[0] : new string[values.Length];
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            Allocator.RecordDiagnosticManagedCreationSite((IntPtr)copy,
                Allocator.R13SiteLaunchArguments);
#endif
#if UEFI_DIAGNOSTIC_RING3_PHASE35R13_ALLOC_LEDGER
            Allocator.CurrentDiagnosticManagedCreationSite = previousCreationSite;
#endif
            if (values == null || values.Length == 0) return copy;
            for (int i = 0; i < values.Length; i++) copy[i] = values[i];
            return copy;
        }

        private static string[] CopyStrings(string[] values) {
            return CloneStrings(values);
        }

        public override void Dispose() {
            if (_disposed) return;
            _disposed = true;
            _arguments.Dispose();
            FileSystemMountLease lease = _fileSystemMountLease;
            _fileSystemMountLease = null;
            if (lease != null) lease.Dispose();
            base.Dispose();
        }

        /// <summary>
        /// Create a canonical request after name/alias resolution without
        /// changing the bounded launch context.  Factories receive the stable
        /// application identity even when the original caller used a legacy
        /// display name.
        /// </summary>
        internal LaunchRequest WithTargetAppId(string appId) {
            if (string.IsNullOrEmpty(appId) ||
                (TargetAppId != null && TargetAppId == appId)) return this;
            LaunchRequest clone = new LaunchRequest(appId, null, _arguments, Document, Verb,
                SourceShellObjectId, TargetKind, ShellTargetKind,
                ShellTargetValue, ActivationIntent);
            clone._fileSystemMountLease = TakeFileSystemMountLease();
            return clone;
        }

        public static string TargetKindNameOf(LaunchRequestTargetKind kind) {
            switch (kind) {
                case LaunchRequestTargetKind.Application: return "Application";
                case LaunchRequestTargetKind.FileOpen: return "FileOpen";
                case LaunchRequestTargetKind.GxmDocument: return "GxmDocument";
                case LaunchRequestTargetKind.ShellObject: return "ShellObject";
                default: return "Unknown";
            }
        }

        public static string ActivationIntentNameOf(
                LaunchActivationIntent intent) {
            switch (intent) {
                case LaunchActivationIntent.PolicyDefault: return "PolicyDefault";
                case LaunchActivationIntent.Launch: return "Launch";
                case LaunchActivationIntent.ActivateExisting:
                    return "ActivateExisting";
                case LaunchActivationIntent.NewInstance: return "NewInstance";
                default: return "Unknown";
            }
        }
    }

    /// <summary>
    /// Typed/bounded launch result.  InstanceHandle is the stable Phase 2
    /// identity; InstanceId remains a compatibility string projection.
    /// </summary>
    public sealed class LaunchResult {
        public bool Success { get; private set; }
        public string AppId { get; private set; }
        public ApplicationInstanceHandle InstanceHandle { get; private set; }
        public string InstanceId {
            get { return InstanceHandle.IsValid ? InstanceHandle.ToString() : null; }
        }
        public LaunchActivationState ActivationState { get; private set; }
        public LaunchErrorCode ErrorCode { get; private set; }
        public string ActivationStateName {
            get { return ActivationStateNameOf(ActivationState); }
        }
        public string ErrorCodeName { get { return ErrorCodeNameOf(ErrorCode); } }
        public string BoundedDiagnostic { get; private set; }

        private LaunchResult(bool success, string appId,
                             ApplicationInstanceHandle instanceHandle,
                             LaunchActivationState activationState,
                             LaunchErrorCode errorCode, string diagnostic) {
            Success = success;
            AppId = appId;
            InstanceHandle = instanceHandle;
            ActivationState = activationState;
            ErrorCode = errorCode;
            BoundedDiagnostic = BoundDiagnostic(diagnostic);
        }

        public static LaunchResult Succeeded(string appId) {
            return new LaunchResult(true, appId, ApplicationInstanceHandle.None,
                LaunchActivationState.Activated, LaunchErrorCode.Success, null);
        }

        internal static LaunchResult Succeeded(string appId,
                                               ApplicationInstanceHandle handle,
                                               LaunchActivationState activationState) {
            return new LaunchResult(true, appId, handle, activationState,
                LaunchErrorCode.Success, null);
        }

        public static LaunchResult Failed(LaunchErrorCode errorCode,
                                          string diagnostic, string appId) {
            if (errorCode == LaunchErrorCode.Success)
                errorCode = LaunchErrorCode.InitializationFailed;
            return new LaunchResult(false, appId, ApplicationInstanceHandle.None,
                LaunchActivationState.Failed, errorCode, diagnostic);
        }

        public static string ActivationStateNameOf(LaunchActivationState state) {
            switch (state) {
                case LaunchActivationState.None: return "None";
                case LaunchActivationState.Created: return "Created";
                case LaunchActivationState.Activated: return "Activated";
                case LaunchActivationState.Failed: return "Failed";
                default: return "Unknown";
            }
        }

        public static string ErrorCodeNameOf(LaunchErrorCode code) {
            switch (code) {
                case LaunchErrorCode.Success: return "Success";
                case LaunchErrorCode.NotFound: return "NotFound";
                case LaunchErrorCode.AmbiguousTarget: return "AmbiguousTarget";
                case LaunchErrorCode.UnsupportedTarget: return "UnsupportedTarget";
                case LaunchErrorCode.MalformedRequest: return "MalformedRequest";
                case LaunchErrorCode.ResourceUnavailable: return "ResourceUnavailable";
                case LaunchErrorCode.PermissionDenied: return "PermissionDenied";
                case LaunchErrorCode.InitializationFailed: return "InitializationFailed";
                case LaunchErrorCode.ActivationFailed: return "ActivationFailed";
                case LaunchErrorCode.AlreadyTerminated: return "AlreadyTerminated";
                case LaunchErrorCode.BackendUnavailable: return "BackendUnavailable";
                default: return "Unknown";
            }
        }

        private static string BoundDiagnostic(string diagnostic) {
            if (string.IsNullOrEmpty(diagnostic)) return diagnostic;
            const int maxDiagnosticLength = 192;
            if (diagnostic.Length <= maxDiagnosticLength) return diagnostic;
            return diagnostic.Substring(0, maxDiagnosticLength);
        }
    }

    /// <summary>
    /// A typed shell target projected from the existing C# shell registry.
    /// </summary>
    public sealed class ShellObjectTarget {
        public string ShellObjectId { get; private set; }
        public string DisplayName { get; private set; }
        public ApplicationShellTargetKind TargetKind { get; private set; }
        public ApplicationShellOperation Operation { get; private set; }
        public string CanonicalTarget { get; private set; }
        public string DefaultHandlerAppId { get; private set; }
        public bool SystemOnly { get; private set; }
        public bool RiskyDestructive { get; private set; }
        public bool RecordRecentPrograms { get; private set; }

        internal ShellObjectTarget(string shellObjectId, string displayName,
                                   ApplicationShellTargetKind targetKind,
                                   ApplicationShellOperation operation,
                                   string canonicalTarget,
                                   string defaultHandlerAppId,
                                   bool systemOnly, bool riskyDestructive,
                                   bool recordRecentPrograms) {
            ShellObjectId = shellObjectId;
            DisplayName = displayName;
            TargetKind = targetKind;
            Operation = operation;
            CanonicalTarget = canonicalTarget;
            DefaultHandlerAppId = defaultHandlerAppId;
            SystemOnly = systemOnly;
            RiskyDestructive = riskyDestructive;
            RecordRecentPrograms = recordRecentPrograms;
        }
    }

    /// <summary>
    /// Static metadata projection over the proven twelve-entry resolver.
    /// There is no dynamic package scan in Phase 1.
    /// </summary>
    public static class ApplicationDescriptorRegistry {
        private static List<ApplicationDescriptor> _descriptors;
        private static bool _valid;
        private static string _validationFailure;

        internal static void ResetForKernelBoot() {
            _descriptors = null;
            _valid = false;
            _validationFailure = null;
        }

        public static void Initialize() {
            if (_descriptors != null) return;
            _descriptors = new List<ApplicationDescriptor>();
            AppLaunchResolver.InitializeDefaultDescriptors();
            int count = AppLaunchResolver.DescriptorCount;
            for (int i = 0; i < count; i++) {
                AppDescriptor legacy = AppLaunchResolver.GetDescriptorAt(i);
                if (legacy == null) continue;
                _descriptors.Add(Project(legacy));
            }
            _valid = Validate(_descriptors, out _validationFailure);
        }

        public static int Count {
            get { Initialize(); return _descriptors.Count; }
        }

        public static bool IsValid {
            get { Initialize(); return _valid; }
        }

        public static string ValidationFailure {
            get { Initialize(); return _validationFailure; }
        }

        public static ApplicationDescriptor GetAt(int index) {
            Initialize();
            return index >= 0 && index < _descriptors.Count ? _descriptors[index] : null;
        }

        public static bool TryGetById(string appId, out ApplicationDescriptor descriptor) {
            Initialize();
            descriptor = null;
            if (string.IsNullOrEmpty(appId)) return false;
            for (int i = 0; i < _descriptors.Count; i++) {
                if (TextEqualsIgnoreCase(_descriptors[i].AppId, appId)) {
                    descriptor = _descriptors[i];
                    return true;
                }
            }
            return false;
        }

        public static bool TryResolve(LaunchRequest request,
                                      out ApplicationDescriptor descriptor,
                                      out string matchedAlias,
                                      out LaunchResult failure) {
            Initialize();
            descriptor = null;
            matchedAlias = null;
            failure = null;
            if (request == null || !request.IsValid) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    request == null ? "Launch request is null" : request.ValidationError,
                    null);
                return false;
            }
            if (request.TargetKind != LaunchRequestTargetKind.Application) {
                failure = LaunchResult.Failed(LaunchErrorCode.UnsupportedTarget,
                    "Request is not an application target", request.TargetAppId);
                return false;
            }
            string input = !string.IsNullOrEmpty(request.TargetAppId)
                ? request.TargetAppId : request.TargetNameOrAlias;
            AppLaunchResolution legacy = AppLaunchResolver.Resolve(input);
            try {
                if (!legacy.Success ||
                        !TryGetById(legacy.AppId, out descriptor)) {
                    failure = LaunchResult.Failed(LaunchErrorCode.NotFound,
                        legacy.FailureReason ??
                            "No matching application descriptor", null);
                    return false;
                }
                matchedAlias = legacy.MatchedAlias;
                return true;
            } finally {
                legacy.Dispose();
            }
        }

        public static bool RunSelfTest() {
            Initialize();
            int passed = 0;
            int failed = 0;
            string failure = null;

            string[] expectedIds = new string[] {
                "gxos.builtin.calculator",
                "gxos.builtin.files",
                "gxos.builtin.console",
                "gxos.builtin.devices",
                "gxos.builtin.diskmanager",
                "gxos.builtin.displayoptions",
                "gxos.builtin.firewall",
                "gxos.builtin.notepad",
                "gxos.builtin.paint",
                "gxos.builtin.taskmanager",
                "gxos.builtin.imageviewer",
                "gxos.builtin.wavplayer"
            };

            Check(Count == expectedIds.Length, "descriptor count", ref passed,
                ref failed, ref failure);
            for (int i = 0; i < expectedIds.Length; i++) {
                ApplicationDescriptor descriptor = GetAt(i);
                Check(descriptor != null && descriptor.AppId == expectedIds[i] &&
                      !string.IsNullOrEmpty(descriptor.Version) &&
                      !string.IsNullOrEmpty(descriptor.ResourceKey) &&
                      descriptor.ApplicationClass == ApplicationClass.BuiltIn,
                      "descriptor identity " + i.ToString(), ref passed,
                      ref failed, ref failure);
            }
            Check(IsValid, "descriptor validation", ref passed, ref failed,
                ref failure);

            ApplicationDescriptor calculator;
            ApplicationDescriptor console;
            ApplicationDescriptor imageViewer;
            ApplicationDescriptor wavPlayer;
            ApplicationDescriptor files;
            ApplicationDescriptor displayOptions;
            ApplicationDescriptor firewall;
            ApplicationDescriptor taskManager;
            bool policyProjection =
                TryGetById("gxos.builtin.calculator", out calculator) &&
                TryGetById("gxos.builtin.console", out console) &&
                TryGetById("gxos.builtin.imageviewer", out imageViewer) &&
                TryGetById("gxos.builtin.wavplayer", out wavPlayer) &&
                TryGetById("gxos.builtin.files", out files) &&
                TryGetById("gxos.builtin.displayoptions", out displayOptions) &&
                TryGetById("gxos.builtin.firewall", out firewall) &&
                TryGetById("gxos.builtin.taskmanager", out taskManager) &&
                calculator.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.MultiInstance &&
                calculator.ShellPolicy.CloseWhenLastWindowClosed &&
                !calculator.ShellPolicy.AllowZeroWindows &&
                files.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.MultiInstance &&
                files.ShellPolicy.CloseWhenLastWindowClosed &&
                console.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                !console.ShellPolicy.CloseWhenLastWindowClosed &&
                console.ShellPolicy.AllowZeroWindows &&
                imageViewer.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                !imageViewer.ShellPolicy.CloseWhenLastWindowClosed &&
                wavPlayer.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                !wavPlayer.ShellPolicy.CloseWhenLastWindowClosed &&
                displayOptions.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                displayOptions.ShellPolicy.CloseWhenLastWindowClosed &&
                !displayOptions.ShellPolicy.AllowZeroWindows &&
                firewall.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                !firewall.ShellPolicy.CloseWhenLastWindowClosed &&
                firewall.ShellPolicy.AllowZeroWindows &&
                taskManager.ShellPolicy.InstancePolicy ==
                    ApplicationInstancePolicy.ReuseExisting &&
                taskManager.ShellPolicy.CloseWhenLastWindowClosed &&
                !taskManager.ShellPolicy.AllowZeroWindows;
            Check(policyProjection, "instance policy projection", ref passed,
                ref failed, ref failure);

            LaunchRequest aliasRequest = LaunchRequest.ForName("File Explorer");
            ApplicationDescriptor aliasDescriptor;
            string matchedAlias;
            LaunchResult resolutionFailure;
            bool aliasOk = TryResolve(aliasRequest, out aliasDescriptor,
                out matchedAlias, out resolutionFailure) &&
                aliasDescriptor.AppId == "gxos.builtin.files" &&
                matchedAlias == "File Explorer";
            Check(aliasOk, "alias canonicalization", ref passed, ref failed,
                ref failure);

            LaunchRequest unknownRequest = LaunchRequest.ForAppId(
                "gxos.builtin.notreal", null, null,
                LaunchActivationIntent.Launch);
            bool unknownRejected = !TryResolve(unknownRequest, out aliasDescriptor,
                out matchedAlias, out resolutionFailure) &&
                resolutionFailure != null &&
                resolutionFailure.ErrorCode == LaunchErrorCode.NotFound;
            Check(unknownRejected, "unknown app bounded failure", ref passed,
                ref failed, ref failure);

            LaunchRequest unknownAliasRequest = LaunchRequest.ForName(
                "Definitely Not A Real App");
            bool unknownAliasRejected = !TryResolve(unknownAliasRequest,
                out aliasDescriptor, out matchedAlias, out resolutionFailure) &&
                resolutionFailure != null &&
                resolutionFailure.ErrorCode == LaunchErrorCode.NotFound;
            Check(unknownAliasRejected, "unknown alias bounded failure",
                ref passed, ref failed, ref failure);

            string[] arguments = new string[] { "--safe", "document.txt" };
            LaunchRequest documentRequest = LaunchRequest.ForFile(
                "gxos.builtin.notepad", "Programs/document.txt", arguments,
                "open", "gxos.shell.computerfiles", false,
                LaunchActivationIntent.Launch);
            Check(documentRequest.IsValid &&
                  documentRequest.TargetAppId == "gxos.builtin.notepad" &&
                  documentRequest.TargetKind == LaunchRequestTargetKind.FileOpen &&
                  documentRequest.Document == "Programs/document.txt" &&
                  documentRequest.Verb == "open" &&
                  documentRequest.ArgumentCount == 2 &&
                  documentRequest.Arguments[0] == "--safe" &&
                  documentRequest.SourceShellObjectId == "gxos.shell.computerfiles" &&
                  documentRequest.ActivationIntent == LaunchActivationIntent.Launch,
                  "document argument source preservation", ref passed,
                  ref failed, ref failure);

            LaunchRequest malformedRequest = LaunchRequest.ForName(null);
            ApplicationDescriptor ignoredDescriptor;
            bool malformedRejected = !TryResolve(malformedRequest,
                out ignoredDescriptor, out matchedAlias, out resolutionFailure) &&
                resolutionFailure != null &&
                resolutionFailure.ErrorCode == LaunchErrorCode.MalformedRequest;
            Check(malformedRejected, "malformed request bounded failure", ref passed,
                ref failed, ref failure);

            FileAssociationResolution association = FileAssociationRegistry.Resolve(".txt");
            Check(association.Success && association.AppId == "gxos.builtin.notepad",
                "association canonical handler", ref passed, ref failed,
                ref failure);

            ApplicationAssociation unknownAssociation;
            LaunchRequest unknownFileRequest;
            LaunchResult unknownAssociationFailure;
            bool unknownAssociationRejected =
                !ModernFileAssociationAdapter.TryCreateLaunchRequest(
                    "Programs/unknown.zzz", null, out unknownAssociation,
                    out unknownFileRequest, out unknownAssociationFailure) &&
                unknownAssociationFailure != null &&
                unknownAssociationFailure.ErrorCode == LaunchErrorCode.UnsupportedTarget;
            Check(unknownAssociationRejected,
                "unknown association bounded failure", ref passed,
                ref failed, ref failure);

            ShellObjectTarget shellTarget;
            LaunchRequest shellRequest;
            ShellObjectResolution shellResolution;
            LaunchResult shellFailure;
            bool shellOk = ModernShellAdapter.TryCreateLaunchRequest(
                "File Explorer", out shellTarget, out shellRequest,
                out shellResolution, out shellFailure) &&
                shellTarget.ShellObjectId == "gxos.shell.computerfiles" &&
                shellTarget.Operation ==
                    ApplicationShellOperation.LaunchApplication &&
                shellRequest.SourceShellObjectId == "gxos.shell.computerfiles" &&
                shellRequest.TargetAppId == "gxos.builtin.files";
            Check(shellOk, "shell typed request", ref passed, ref failed,
                ref failure);

            bool serverFilesIdOk = ModernShellAdapter.TryCreateLaunchRequest(
                "gxos.shell.files", out shellTarget, out shellRequest,
                out shellResolution, out shellFailure) &&
                shellTarget.ShellObjectId == "gxos.shell.computerfiles" &&
                shellTarget.TargetKind == ApplicationShellTargetKind.Virtual &&
                shellTarget.Operation ==
                    ApplicationShellOperation.LaunchApplication &&
                shellRequest.SourceShellObjectId ==
                    "gxos.shell.computerfiles" &&
                shellRequest.TargetAppId == "gxos.builtin.files" &&
                shellResolution.Input == "gxos.shell.files" &&
                shellResolution.MatchedAlias == "gxos.shell.files";
            Check(serverFilesIdOk, "Server shell identity bridge",
                ref passed, ref failed, ref failure);

            string[] serverFilesAliases = new string[] {
                "Files", "File Manager", "FileExplorer"
            };
            bool serverFilesAliasesOk = true;
            for (int i = 0; i < serverFilesAliases.Length; i++) {
                string serverAlias = serverFilesAliases[i];
                if (!ModernShellAdapter.TryCreateLaunchRequest(serverAlias,
                        out shellTarget, out shellRequest, out shellResolution,
                        out shellFailure) ||
                        shellTarget.ShellObjectId != "gxos.shell.computerfiles" ||
                        shellRequest.TargetAppId != "gxos.builtin.files" ||
                        shellResolution.MatchedAlias != serverAlias) {
                    serverFilesAliasesOk = false;
                    break;
                }
            }
            Check(serverFilesAliasesOk, "Server shell alias bridge",
                ref passed, ref failed, ref failure);

            bool serverFileExplorerAliasOk =
                ModernShellAdapter.TryCreateLaunchRequest("File Explorer",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) &&
                shellTarget.ShellObjectId == "gxos.shell.computerfiles" &&
                shellTarget.Operation ==
                    ApplicationShellOperation.LaunchApplication &&
                shellRequest.TargetAppId == "gxos.builtin.files";
            Check(serverFileExplorerAliasOk,
                "Server File Explorer alias preserves app launch",
                ref passed, ref failed, ref failure);

            bool csharpShellIdPreserved =
                ModernShellAdapter.TryCreateLaunchRequest(
                    "gxos.shell.computerfiles", out shellTarget,
                    out shellRequest, out shellResolution, out shellFailure) &&
                shellTarget.ShellObjectId == "gxos.shell.computerfiles" &&
                shellRequest.TargetAppId == "gxos.builtin.files";
            Check(csharpShellIdPreserved, "C# shell identity preserved",
                ref passed, ref failed, ref failure);

            int descriptorCountBeforeRepeatedResolution = Count;
            bool repeatedResolutionStable = true;
            for (int i = 0; i < 8; i++) {
                if (!ModernShellAdapter.TryCreateLaunchRequest(
                        "gxos.shell.files", out shellTarget, out shellRequest,
                        out shellResolution, out shellFailure) ||
                        shellTarget.ShellObjectId !=
                            "gxos.shell.computerfiles" ||
                        shellRequest.TargetAppId != "gxos.builtin.files") {
                    repeatedResolutionStable = false;
                    break;
                }
            }
            Check(repeatedResolutionStable &&
                  Count == descriptorCountBeforeRepeatedResolution,
                  "repeated Server shell resolution is stable", ref passed,
                  ref failed, ref failure);

            bool rootTargetKindPreserved =
                ModernShellAdapter.TryCreateLaunchRequest("Root",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) &&
                shellResolution.Kind == ShellObjectKind.FileSystemLocation &&
                shellTarget.TargetKind == ApplicationShellTargetKind.FileSystem &&
                shellTarget.Operation == ApplicationShellOperation.OpenFolder &&
                shellTarget.CanonicalTarget == "/" &&
                shellTarget.DefaultHandlerAppId == "gxos.builtin.files" &&
                shellRequest.SourceShellObjectId == "gxos.shell.root" &&
                shellRequest.TargetAppId == "gxos.builtin.files" &&
                shellRequest.ShellTargetValue == "/" &&
                shellRequest.ShellTargetKind ==
                    ApplicationShellTargetKind.FileSystem;
            Check(rootTargetKindPreserved, "C# root projects to typed folder activation",
                ref passed, ref failed, ref failure);

            string[] serverRootInputs = new string[] {
                "gxos.shell.this-system", "This System", "Computer"
            };
            bool serverRootIdentityAndOperationPreserved = true;
            for (int i = 0; i < serverRootInputs.Length; i++) {
                string serverRootInput = serverRootInputs[i];
                if (!ModernShellAdapter.TryCreateLaunchRequest(
                        serverRootInput, out shellTarget, out shellRequest,
                        out shellResolution, out shellFailure) ||
                        shellTarget.ShellObjectId != "gxos.shell.root" ||
                        shellTarget.Operation !=
                            ApplicationShellOperation.OpenFolder ||
                        shellTarget.TargetKind !=
                            ApplicationShellTargetKind.FileSystem ||
                        shellTarget.CanonicalTarget != "/" ||
                        shellTarget.DefaultHandlerAppId !=
                            "gxos.builtin.files" ||
                        shellResolution.Input != serverRootInput ||
                        shellResolution.MatchedAlias != serverRootInput ||
                        shellRequest.SourceShellObjectId !=
                            "gxos.shell.root" ||
                        shellRequest.TargetAppId != "gxos.builtin.files" ||
                        shellRequest.ShellTargetValue != "/" ||
                        shellRequest.ShellTargetKind !=
                            ApplicationShellTargetKind.FileSystem ||
                        shellRequest.ActivationIntent !=
                            LaunchActivationIntent.Launch) {
                    serverRootIdentityAndOperationPreserved = false;
                    break;
                }
            }
            Check(serverRootIdentityAndOperationPreserved,
                "Server This System maps to the local C# Root folder operation",
                ref passed, ref failed, ref failure);

            ApplicationShellOpenRequest typedFolderServiceRequest =
                ApplicationShellOpenRequest.ForShellFolder(
                    "gxos.shell.root", "/Documents");
            bool csharpFolderValuePreserved =
                ModernShellAdapter.TryCreateFolderLaunchRequest(
                    "gxos.shell.root", "/Documents", out shellTarget,
                    out shellRequest, out shellResolution, out shellFailure) &&
                typedFolderServiceRequest.IsValid &&
                typedFolderServiceRequest.TargetKind ==
                    ApplicationShellOpenTargetKind.ShellFolder &&
                typedFolderServiceRequest.Target == "gxos.shell.root" &&
                typedFolderServiceRequest.ShellTargetValue == "/Documents" &&
                shellTarget.Operation == ApplicationShellOperation.OpenFolder &&
                shellTarget.CanonicalTarget == "/Documents" &&
                shellRequest.TargetKind == LaunchRequestTargetKind.ShellObject &&
                shellRequest.ShellTargetKind ==
                    ApplicationShellTargetKind.FileSystem &&
                shellRequest.ShellTargetValue == "/Documents" &&
                shellRequest.TargetAppId == "gxos.builtin.files" &&
                shellRequest.ActivationIntent == LaunchActivationIntent.Launch;
            Check(csharpFolderValuePreserved,
                "typed C# folder target preserves canonical path",
                ref passed, ref failed, ref failure);

            ApplicationShellOpenRequest malformedFolderServiceRequest =
                ApplicationShellOpenRequest.ForShellFolder(
                    "gxos.shell.root", "/Documents/../Pictures");
            bool malformedFolderValueRejected =
                !malformedFolderServiceRequest.IsValid &&
                !ModernShellAdapter.TryCreateFolderLaunchRequest(
                    "gxos.shell.root", "/Documents/../Pictures",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.MalformedRequest;
            Check(malformedFolderValueRejected,
                "noncanonical folder value is rejected before launch",
                ref passed, ref failed, ref failure);

            bool serverRootFolderBindingSupported =
                ModernShellAdapter.TryCreateFolderLaunchRequest(
                    "gxos.shell.this-system", "/", out shellTarget,
                    out shellRequest, out shellResolution, out shellFailure) &&
                shellTarget.ShellObjectId == "gxos.shell.root" &&
                shellTarget.Operation == ApplicationShellOperation.OpenFolder &&
                shellTarget.CanonicalTarget == "/" &&
                shellResolution.Input == "gxos.shell.this-system" &&
                shellRequest.SourceShellObjectId == "gxos.shell.root" &&
                shellRequest.TargetAppId == "gxos.builtin.files" &&
                shellRequest.ShellTargetValue == "/" &&
                shellRequest.ActivationIntent == LaunchActivationIntent.Launch;
            Check(serverRootFolderBindingSupported,
                "Server root supports only typed local-root folder activation",
                ref passed, ref failed, ref failure);

            bool serverNonRootFolderBindingUnsupported =
                !ModernShellAdapter.TryCreateFolderLaunchRequest(
                    "gxos.shell.documents", "/Documents", out shellTarget,
                    out shellRequest, out shellResolution, out shellFailure) &&
                shellFailure != null && shellFailure.ErrorCode ==
                    LaunchErrorCode.UnsupportedTarget;
            bool serverRootNonRootPathMalformed =
                !ModernShellAdapter.TryCreateFolderLaunchRequest(
                    "gxos.shell.this-system", "/Documents", out shellTarget,
                    out shellRequest, out shellResolution, out shellFailure) &&
                shellFailure != null && shellFailure.ErrorCode ==
                    LaunchErrorCode.MalformedRequest;
            Check(serverNonRootFolderBindingUnsupported &&
                  serverRootNonRootPathMalformed,
                "Server non-root folders stay unsupported and root value is fixed",
                ref passed, ref failed, ref failure);

            bool deviceTargetKindPreserved =
                ModernShellAdapter.TryCreateLaunchRequest("USB Drive 0",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) &&
                shellResolution.Kind == ShellObjectKind.DeviceVolume &&
                shellTarget.TargetKind == ApplicationShellTargetKind.FileSystem &&
                shellTarget.Operation ==
                    ApplicationShellOperation.OpenDeviceVolume &&
                shellTarget.CanonicalTarget == "USB Drive 0" &&
                shellRequest.ShellTargetKind ==
                    ApplicationShellTargetKind.FileSystem;
            Check(deviceTargetKindPreserved, "device volume target preserved",
                ref passed, ref failed, ref failure);

            bool validTypedAction =
                ModernShellAdapter.TryCreateTypedActionLaunchRequest(
                    "Install to Hard Drive", out shellTarget, out shellRequest,
                    out shellResolution, out shellFailure) &&
                shellTarget.TargetKind == ApplicationShellTargetKind.Action &&
                shellTarget.Operation ==
                    ApplicationShellOperation.InvokeSystemAction &&
                shellRequest.ShellTargetKind ==
                    ApplicationShellTargetKind.Action &&
                shellRequest.ShellTargetValue == "HDInstaller";
            Check(validTypedAction, "typed shell action preserved", ref passed,
                ref failed, ref failure);

            bool nonActionRejectedByActionRoute =
                !ModernShellAdapter.TryCreateTypedActionLaunchRequest(
                    "gxos.shell.files", out shellTarget, out shellRequest,
                    out shellResolution, out shellFailure) &&
                shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.UnsupportedTarget &&
                shellRequest == null;
            Check(nonActionRejectedByActionRoute,
                "non-action rejected by typed action route", ref passed,
                ref failed, ref failure);

            bool emptyShellRequestMalformed =
                !ModernShellAdapter.TryCreateLaunchRequest(string.Empty,
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.MalformedRequest;
            Check(emptyShellRequestMalformed,
                "empty shell request is malformed", ref passed, ref failed,
                ref failure);

            string overlongShellInput = new string(
                new char[LaunchRequest.MaxTextLength + 1]);
            bool overlongShellRequestMalformed =
                !ModernShellAdapter.TryCreateLaunchRequest(overlongShellInput,
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.MalformedRequest;
            Check(overlongShellRequestMalformed,
                "overlong shell request is malformed", ref passed, ref failed,
                ref failure);

            bool unsupportedServerAliasRejected =
                !ModernShellAdapter.TryCreateLaunchRequest("Documents",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.UnsupportedTarget;
            Check(unsupportedServerAliasRejected,
                "unsupported Server shell alias is explicit", ref passed,
                ref failed, ref failure);

            string[] unsupportedServerTargets = new string[] {
                "gxos.shell.documents", "Documents",
                "gxos.shell.pictures", "Pictures",
                "gxos.shell.music", "Music",
                "gxos.shell.network", "Network",
                "gxos.shell.settings", "Settings", "System Settings",
                "Display Options", "Display Settings", "Desktop Background",
                "Wallpaper", "gxos.shell.control-panel", "Control Panel",
                "gxos.shell.desktop", "Desktop", "Desktop Home",
                "Go to Desktop", "gxos.shell.trash-open", "Trash"
            };
            bool allKnownServerTargetsUnsupported = true;
            for (int i = 0; i < unsupportedServerTargets.Length; i++) {
                if (ModernShellAdapter.TryCreateLaunchRequest(
                        unsupportedServerTargets[i], out shellTarget,
                        out shellRequest, out shellResolution,
                        out shellFailure) || shellFailure == null ||
                        shellFailure.ErrorCode !=
                            LaunchErrorCode.UnsupportedTarget) {
                    allKnownServerTargetsUnsupported = false;
                    break;
                }
            }
            Check(allKnownServerTargetsUnsupported,
                "all unverified Server targets remain unsupported",
                ref passed, ref failed, ref failure);

            bool exactCaseShellNamesRetained =
                !ModernShellAdapter.TryCreateLaunchRequest("gxos.shell.Files",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.NotFound &&
                !ModernShellAdapter.TryCreateLaunchRequest("file explorer",
                    out shellTarget, out shellRequest, out shellResolution,
                    out shellFailure) && shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.NotFound;
            Check(exactCaseShellNamesRetained,
                "shell identity and alias matching remains exact case",
                ref passed, ref failed, ref failure);

            bool unknownShellRejected = !ModernShellAdapter.TryCreateLaunchRequest(
                "Unknown shell object", out shellTarget, out shellRequest,
                out shellResolution, out shellFailure) &&
                shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.NotFound;
            Check(unknownShellRejected, "unknown shell bounded failure",
                ref passed, ref failed, ref failure);

            bool unknownServerShellRejected =
                !ModernShellAdapter.TryCreateLaunchRequest(
                    "gxos.shell.not-real", out shellTarget, out shellRequest,
                    out shellResolution, out shellFailure) &&
                shellFailure != null &&
                shellFailure.ErrorCode == LaunchErrorCode.NotFound;
            Check(unknownServerShellRejected,
                "unknown Server shell ID remains not found", ref passed,
                ref failed, ref failure);

            AppLaunchResolver.EmitSelfTestSummary("AppModelPhase1", passed,
                failed, failure);
            return failed == 0;
        }

        private static ApplicationDescriptor Project(AppDescriptor legacy) {
            string[] aliases = legacy.LegacyAliases ?? new string[0];
            ApplicationAssociation[] associations =
                ApplicationAssociationRegistry.GetForHandler(legacy.AppId);
            bool acceptsDocuments = associations.Length != 0;
            bool acceptsFolders = legacy.AppId == "gxos.builtin.files";
            ApplicationInstancePolicy instancePolicy =
                ApplicationInstancePolicy.MultiInstance;
            bool closeWhenLastWindowClosed = true;
            bool allowZeroWindows = false;
            if (legacy.AppId == "gxos.builtin.console" ||
                legacy.AppId == "gxos.builtin.imageviewer" ||
                legacy.AppId == "gxos.builtin.wavplayer" ||
                legacy.AppId == "gxos.builtin.displayoptions" ||
                legacy.AppId == "gxos.builtin.taskmanager") {
                // These descriptors intentionally reuse the existing
                // managed helper/window.  The singleton is an instance
                // policy, not a replacement for descriptor identity.
                instancePolicy = ApplicationInstancePolicy.ReuseExisting;
                closeWhenLastWindowClosed =
                    legacy.AppId != "gxos.builtin.console" &&
                    legacy.AppId != "gxos.builtin.wavplayer" &&
                    legacy.AppId != "gxos.builtin.imageviewer";
                allowZeroWindows = !closeWhenLastWindowClosed;
            }
            if (legacy.AppId == "gxos.builtin.firewall") {
                // Firewall owns a persistent service window.  Closing the
                // view deactivates the instance; the service can recreate the
                // helper on its next activation without retaining ownership.
                instancePolicy = ApplicationInstancePolicy.ReuseExisting;
                closeWhenLastWindowClosed = false;
                allowZeroWindows = true;
            }
            return new ApplicationDescriptor(
                legacy.AppId,
                legacy.DisplayName,
                "1.0.0",
                ResourceKeyFor(legacy.AppId),
                ApplicationClass.BuiltIn,
                aliases,
                new string[0],
                associations,
                new ApplicationLaunchEntry[] {
                    new ApplicationLaunchEntry("x64", legacy.DispatchName,
                        "managed", "managed-csharp-uefi")
                },
                new ApplicationShellPolicy(true, true, true,
                    acceptsDocuments, acceptsFolders, instancePolicy,
                    closeWhenLastWindowClosed, allowZeroWindows));
        }

        private static string ResourceKeyFor(string appId) {
            if (appId == "gxos.builtin.calculator") return "app.calculator";
            if (appId == "gxos.builtin.files") return "app.files";
            if (appId == "gxos.builtin.console") return "app.console";
            if (appId == "gxos.builtin.devices") return "app.devices";
            if (appId == "gxos.builtin.diskmanager") return "app.diskmanager";
            if (appId == "gxos.builtin.displayoptions") return "app.displayoptions";
            if (appId == "gxos.builtin.firewall") return "app.firewall";
            if (appId == "gxos.builtin.notepad") return "app.notepad";
            if (appId == "gxos.builtin.paint") return "app.paint";
            if (appId == "gxos.builtin.taskmanager") return "app.taskmanager";
            if (appId == "gxos.builtin.imageviewer") return "app.imageviewer";
            if (appId == "gxos.builtin.wavplayer") return "app.wavplayer";
            return "app.unknown";
        }

        private static bool Validate(List<ApplicationDescriptor> descriptors,
                                     out string failure) {
            failure = null;
            if (descriptors == null) {
                failure = "Descriptor list is null";
                return false;
            }
            for (int i = 0; i < descriptors.Count; i++) {
                ApplicationDescriptor descriptor = descriptors[i];
                if (descriptor == null || string.IsNullOrEmpty(descriptor.AppId) ||
                    string.IsNullOrEmpty(descriptor.DisplayName) ||
                    string.IsNullOrEmpty(descriptor.Version)) {
                    failure = "Malformed descriptor at index " + i.ToString();
                    return false;
                }
                for (int a = 0; a < descriptor.AliasCount; a++) {
                    if (string.IsNullOrEmpty(descriptor.GetAlias(a))) {
                        failure = "Malformed application alias";
                        return false;
                    }
                    for (int b = 0; b < a; b++) {
                        if (TextEqualsIgnoreCase(descriptor.GetAlias(a),
                                descriptor.GetAlias(b))) {
                            failure = "Duplicate application alias";
                            return false;
                        }
                    }
                }
                for (int j = 0; j < i; j++) {
                    if (TextEqualsIgnoreCase(descriptor.AppId,
                            descriptors[j].AppId)) {
                        failure = "Duplicate application ID";
                        return false;
                    }
                    for (int a = 0; a < descriptor.AliasCount; a++) {
                        for (int b = 0; b < descriptors[j].AliasCount; b++) {
                            if (TextEqualsIgnoreCase(descriptor.GetAlias(a),
                                    descriptors[j].GetAlias(b))) {
                                failure = "Duplicate application alias";
                                return false;
                            }
                        }
                    }
                }
            }
            return true;
        }

        private static bool TextEqualsIgnoreCase(string a, string b) {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) {
                char ca = a[i];
                char cb = b[i];
                if (ca >= 'A' && ca <= 'Z') ca = (char)(ca + 32);
                if (cb >= 'A' && cb <= 'Z') cb = (char)(cb + 32);
                if (ca != cb) return false;
            }
            return true;
        }

        private static void Check(bool condition, string label, ref int passed,
                                  ref int failed, ref string failure) {
            if (condition) {
                passed++;
                return;
            }
            if (failure == null) failure = label;
            failed++;
        }
    }

    /// <summary>
    /// Typed association projection and document-request adapter.  It never
    /// opens a file; Desktop continues to own the existing direct handlers.
    /// </summary>
    public static class ApplicationAssociationRegistry {
        private static ApplicationAssociation[] _associations;

        internal static void ResetForKernelBoot() { _associations = null; }

        private static void Initialize() {
            if (_associations != null) return;
            int count = FileAssociationRegistry.DescriptorCount;
            _associations = new ApplicationAssociation[count];
            for (int i = 0; i < count; i++) {
                FileAssociationDescriptor legacy =
                    FileAssociationRegistry.GetDescriptorAt(i);
                if (legacy == null) continue;
                ApplicationClass handlerClass = legacy.Kind == AppKind.GxmApp
                    ? ApplicationClass.Gxm : ApplicationClass.BuiltIn;
                _associations[i] = new ApplicationAssociation(
                    legacy.Extension, null, null, "open", legacy.AppId,
                    handlerClass);
            }
        }

        public static int Count {
            get { Initialize(); return _associations.Length; }
        }

        public static ApplicationAssociation GetAt(int index) {
            Initialize();
            return index >= 0 && index < _associations.Length
                ? _associations[index] : null;
        }

        public static bool TryGetByExtension(string extension,
                                             out ApplicationAssociation association) {
            association = null;
            FileAssociationResolution resolved =
                FileAssociationRegistry.Resolve(extension);
            if (!resolved.Success) return false;
            for (int i = 0; i < Count; i++) {
                ApplicationAssociation candidate = GetAt(i);
                if (candidate != null && TextEqualsIgnoreCase(
                        candidate.Extension, resolved.Extension)) {
                    association = candidate;
                    return true;
                }
            }
            return false;
        }

        private static bool TextEqualsIgnoreCase(string a, string b) {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) {
                char ca = a[i];
                char cb = b[i];
                if (ca >= 'A' && ca <= 'Z') ca = (char)(ca + 32);
                if (cb >= 'A' && cb <= 'Z') cb = (char)(cb + 32);
                if (ca != cb) return false;
            }
            return true;
        }

        internal static ApplicationAssociation[] GetForHandler(string appId) {
            List<ApplicationAssociation> values =
                new List<ApplicationAssociation>();
            for (int i = 0; i < Count; i++) {
                ApplicationAssociation association = GetAt(i);
                if (association != null && association.HandlerAppId == appId)
                    values.Add(association);
            }
            ApplicationAssociation[] result =
                new ApplicationAssociation[values.Count];
            for (int i = 0; i < values.Count; i++) result[i] = values[i];
            return result;
        }
    }

    public static class ModernFileAssociationAdapter {
        public static bool TryCreateLaunchRequest(
            string document, string sourceShellObjectId,
            out ApplicationAssociation association,
            out LaunchRequest request, out LaunchResult failure) {
            association = null;
            request = null;
            failure = null;
            FileAssociationResolution legacy =
                FileAssociationRegistry.ResolvePath(document);
            if (!legacy.Success) {
                failure = LaunchResult.Failed(LaunchErrorCode.UnsupportedTarget,
                    legacy.FailureReason, null);
                return false;
            }
            if (!ApplicationAssociationRegistry.TryGetByExtension(
                    legacy.Extension, out association)) {
                failure = LaunchResult.Failed(LaunchErrorCode.UnsupportedTarget,
                    "Association metadata unavailable", legacy.AppId);
                return false;
            }
            bool gxm = association.HandlerClass == ApplicationClass.Gxm;
            request = LaunchRequest.ForFile(
                gxm ? null : association.HandlerAppId,
                document, null, association.Verb, sourceShellObjectId,
                gxm, LaunchActivationIntent.Launch);
            if (!request.IsValid) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    request.ValidationError, association.HandlerAppId);
                request = null;
                return false;
            }
            return true;
        }
    }

    public static class ModernShellAdapter {
        public static bool TryCreateLaunchRequest(
            string input, out ShellObjectTarget target,
            out LaunchRequest request, out ShellObjectResolution resolution,
            out LaunchResult failure) {
            target = null;
            request = null;
            resolution = null;
            failure = null;
            if (!ShellFolderTargetPath.IsValidShellText(input)) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    "Shell object input is empty, invalid, or exceeds its bound",
                    null);
                return false;
            }

            string csharpShellId;
            bool mappedServerIdentity =
                ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                    input, out csharpShellId);
            resolution = ShellObjectRegistry.Resolve(mappedServerIdentity
                ? csharpShellId : input);
            if (!resolution.Success) {
                if (ServerShellObjectCompatibilityAdapter
                        .IsKnownUnsupportedServerObject(input)) {
                    failure = LaunchResult.Failed(
                        LaunchErrorCode.UnsupportedTarget,
                        "Server shell object has no C# launch backend", null);
                    return false;
                }
                failure = LaunchResult.Failed(LaunchErrorCode.NotFound,
                    resolution.FailureReason, null);
                return false;
            }
            if (mappedServerIdentity) {
                resolution.Input = input;
                resolution.MatchedAlias = input;
            }

            ApplicationShellTargetKind targetKind;
            ApplicationShellOperation operation;
            string canonicalTarget;
            string handlerAppId = resolution.AppId;
            string targetNameOrAlias = resolution.ActionName ??
                resolution.DispatchName;
            switch (resolution.Kind) {
                case ShellObjectKind.BuiltInApp:
                    targetKind = ApplicationShellTargetKind.Virtual;
                    canonicalTarget = resolution.DispatchName;
                    operation = ApplicationShellOperation.LaunchApplication;
                    break;
                case ShellObjectKind.FileSystemLocation:
                    targetKind = ApplicationShellTargetKind.FileSystem;
                    canonicalTarget = string.IsNullOrEmpty(resolution.Path)
                        ? "/" : resolution.Path;
                    if (resolution.ShellId == "gxos.shell.root" &&
                            string.IsNullOrEmpty(handlerAppId)) {
                        handlerAppId = "gxos.builtin.files";
                        targetNameOrAlias = "Computer Files";
                    }
                    operation = ApplicationShellOperation.OpenFolder;
                    break;
                case ShellObjectKind.SystemAction:
                    targetKind = ApplicationShellTargetKind.Action;
                    canonicalTarget = resolution.ActionName;
                    operation = ApplicationShellOperation.InvokeSystemAction;
                    break;
                case ShellObjectKind.DeviceVolume:
                    targetKind = ApplicationShellTargetKind.FileSystem;
                    canonicalTarget = resolution.DeviceName;
                    operation = ApplicationShellOperation.OpenDeviceVolume;
                    break;
                case ShellObjectKind.SystemPanel:
                    targetKind = ApplicationShellTargetKind.SystemPanel;
                    canonicalTarget = resolution.TargetValue ?? string.Empty;
                    operation = ApplicationShellOperation.ActivateSystemPanel;
                    break;
                case ShellObjectKind.VirtualObject:
                    targetKind = ApplicationShellTargetKind.Virtual;
                    canonicalTarget = resolution.TargetValue ?? string.Empty;
                    operation = ApplicationShellOperation.OpenVirtualObject;
                    break;
                default:
                    failure = LaunchResult.Failed(
                        LaunchErrorCode.UnsupportedTarget,
                        "Shell object kind has no typed operation",
                        resolution.AppId);
                    return false;
            }
            target = new ShellObjectTarget(resolution.ShellId,
                resolution.DisplayName, targetKind, operation, canonicalTarget,
                handlerAppId, true, false, true);
            if (operation == ApplicationShellOperation.ActivateSystemPanel ||
                    operation == ApplicationShellOperation.OpenVirtualObject) {
                failure = LaunchResult.Failed(
                    LaunchErrorCode.UnsupportedTarget,
                    "Shell target has no verified C# backend",
                    handlerAppId);
                return false;
            }
            request = LaunchRequest.ForShellObject(
                resolution.ShellId, handlerAppId,
                targetNameOrAlias,
                targetKind, canonicalTarget,
                LaunchActivationIntent.Launch);
            if (!request.IsValid) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    request.ValidationError, resolution.AppId);
                request = null;
                return false;
            }
            return true;
        }

        public static bool TryCreateFolderLaunchRequest(
                string shellObjectId, string canonicalFolderPath,
                out ShellObjectTarget target, out LaunchRequest request,
                out ShellObjectResolution resolution, out LaunchResult failure) {
            target = null;
            request = null;
            resolution = null;
            failure = null;
            if (!ShellFolderTargetPath.IsValidShellText(shellObjectId)) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    "Folder shell object ID is empty, invalid, or exceeds its bound",
                    null);
                return false;
            }

            if (!ShellFolderTargetPath.IsCanonicalPath(canonicalFolderPath)) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    "Folder target path is not canonical or exceeds its bound",
                    "gxos.builtin.files");
                return false;
            }

            string csharpShellId;
            bool mappedServerIdentity =
                ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                    shellObjectId, out csharpShellId);
            bool mappedServerRoot = mappedServerIdentity &&
                csharpShellId ==
                    ServerShellObjectCompatibilityAdapter.CSharpRootShellId;
            if (mappedServerRoot && canonicalFolderPath != "/") {
                failure = LaunchResult.Failed(
                    LaunchErrorCode.MalformedRequest,
                    "Server This System only identifies the root folder",
                    "gxos.builtin.files");
                return false;
            }

            resolution = ShellObjectRegistry.Resolve(mappedServerIdentity
                ? csharpShellId : shellObjectId);
            if (!resolution.Success) {
                if (ServerShellObjectCompatibilityAdapter
                        .IsKnownUnsupportedServerObject(shellObjectId)) {
                    failure = LaunchResult.Failed(
                        LaunchErrorCode.UnsupportedTarget,
                        "Server shell folder has no verified C# filesystem binding",
                        null);
                    return false;
                }
                failure = LaunchResult.Failed(LaunchErrorCode.NotFound,
                    resolution.FailureReason, null);
                return false;
            }
            if (mappedServerIdentity) {
                resolution.Input = shellObjectId;
                resolution.MatchedAlias = shellObjectId;
            }
            if (resolution.ShellId != "gxos.shell.root" ||
                    resolution.Kind != ShellObjectKind.FileSystemLocation) {
                failure = LaunchResult.Failed(
                    LaunchErrorCode.UnsupportedTarget,
                    "Folder binding is available only for C# Root",
                    resolution.AppId);
                return false;
            }

            resolution.Input = shellObjectId;
            target = new ShellObjectTarget(resolution.ShellId,
                resolution.DisplayName, ApplicationShellTargetKind.FileSystem,
                ApplicationShellOperation.OpenFolder, canonicalFolderPath,
                "gxos.builtin.files", true, false, true);
            request = LaunchRequest.ForShellObject(resolution.ShellId,
                "gxos.builtin.files", "Computer Files",
                ApplicationShellTargetKind.FileSystem, canonicalFolderPath,
                LaunchActivationIntent.Launch);
            if (!request.IsValid) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    request.ValidationError, "gxos.builtin.files");
                request = null;
                return false;
            }
            return true;
        }

        public static bool TryCreateTypedActionLaunchRequest(
            string input, out ShellObjectTarget target,
            out LaunchRequest request, out ShellObjectResolution resolution,
            out LaunchResult failure) {
            if (!TryCreateLaunchRequest(input, out target, out request,
                    out resolution, out failure)) return false;
            if (target.TargetKind == ApplicationShellTargetKind.Action) {
                return true;
            }

            failure = LaunchResult.Failed(LaunchErrorCode.UnsupportedTarget,
                "Shell object is not a typed system action",
                resolution.AppId);
            target = null;
            request = null;
            return false;
        }
    }

    /// <summary>
    /// Bounded accounting for historical AppCollection callers.  These
    /// counters make compatibility a measurable interface instead of an
    /// invisible alternate application architecture.
    /// </summary>
    public static class AppModelCompatibilityDiagnostics {
        private static int _facadeCalls;
        private static int _modernTranslations;
        private static int _legacyBackendCalls;
        private static int _compatibilityFailures;

        internal static void ResetForKernelBoot() {
            _facadeCalls = 0;
            _modernTranslations = 0;
            _legacyBackendCalls = 0;
            _compatibilityFailures = 0;
        }

        public static int FacadeCalls { get { return _facadeCalls; } }
        public static int ModernTranslations { get { return _modernTranslations; } }
        public static int LegacyBackendCalls { get { return _legacyBackendCalls; } }
        public static int CompatibilityFailures {
            get { return _compatibilityFailures; }
        }

        internal static void RecordFacadeInvocation() {
            _facadeCalls++;
#if UEFI_DIAGNOSTIC_APP_RUNTIME
            Program.MarkUefiAppRuntime("COMPAT_FACADE_CALL");
#endif
        }

        internal static void RecordModernTranslation() {
            _modernTranslations++;
#if UEFI_DIAGNOSTIC_APP_RUNTIME
            Program.MarkUefiAppRuntime("COMPAT_MODERN_TRANSLATION");
#endif
        }

        internal static void RecordLegacyBackendInvocation(string appId) {
            _legacyBackendCalls++;
#if UEFI_DIAGNOSTIC_APP_RUNTIME
            Program.MarkUefiAppRuntime("COMPAT_LEGACY_BACKEND=app=" +
                (appId ?? ""));
#endif
        }

        internal static void RecordCompatibilityFailure() {
            _compatibilityFailures++;
#if UEFI_DIAGNOSTIC_APP_RUNTIME
            Program.MarkUefiAppRuntime("COMPAT_FAILURE");
#endif
        }

        /// <summary>
        /// Exercise the retained public facade with two successful historical
        /// inputs and one bounded invalid input.  Successful windows are
        /// terminated through the instance registry before returning.
        /// </summary>
        internal static bool RunSelfTest(AppCollection collection) {
            if (collection == null) return false;
            int fallbackBefore = ApplicationFactoryRegistry.CompatibilityFallbackLaunches;
            int factoryBefore = ApplicationFactoryRegistry.FactoryLaunches;
            int facadeBefore = FacadeCalls;
            int translationBefore = ModernTranslations;
            int legacyBefore = LegacyBackendCalls;
            int failureBefore = CompatibilityFailures;

            bool calculatorLoaded = collection.Load("Calculator");
            guideXOS.GUI.Window calculatorWindow =
                collection.GetAppObjectForCompatibilityDiagnostic(
                    "Calculator") as guideXOS.GUI.Window;
            bool calculatorInstance = calculatorWindow != null &&
                calculatorWindow.ApplicationInstanceHandle.IsValid;
            if (calculatorInstance) {
                ApplicationInstanceRegistry.TryTerminate(
                    calculatorWindow.ApplicationInstanceHandle,
                    "compatibility facade self-test");
            }

            bool aliasLoaded = collection.Load("File Explorer");
            guideXOS.GUI.Window filesWindow =
                collection.GetAppObjectForCompatibilityDiagnostic(
                    "Computer Files") as guideXOS.GUI.Window;
            bool aliasInstance = filesWindow != null &&
                filesWindow.ApplicationInstanceHandle.IsValid;
            if (aliasInstance) {
                ApplicationInstanceRegistry.TryTerminate(
                    filesWindow.ApplicationInstanceHandle,
                    "compatibility alias self-test");
            }

            bool invalidRejected = !collection.Load("Definitely Not A Real App");
            bool counters = FacadeCalls == facadeBefore + 3 &&
                ModernTranslations == translationBefore + 2 &&
                LegacyBackendCalls == legacyBefore &&
                CompatibilityFailures == failureBefore + 1 &&
                ApplicationFactoryRegistry.CompatibilityFallbackLaunches ==
                    fallbackBefore &&
                ApplicationFactoryRegistry.FactoryLaunches >= factoryBefore + 2;
            bool passed = calculatorLoaded && calculatorInstance &&
                aliasLoaded && aliasInstance && invalidRejected && counters;
            AppLaunchResolver.EmitSelfTestSummary("AppModelPhase5Compatibility",
                passed ? 1 : 0, passed ? 0 : 1,
                passed ? null : "compatibility facade did not translate cleanly");
            return passed;
        }
    }

    /// <summary>
    /// Compatibility boundary for AppCollection.  Resolution is modern and
    /// typed; dispatch remains the existing managed switch in AppCollection.
    /// </summary>
    public static class AppLaunchCompatibilityAdapter {
        public static LaunchResult Launch(AppCollection collection,
                                          LaunchRequest request) {
            AppModelCompatibilityDiagnostics.RecordFacadeInvocation();
            AppLaunchResolution ignoredResolution;
            return Launch(collection, request, out ignoredResolution);
        }

        internal static LaunchResult Launch(AppCollection collection,
                                            LaunchRequest request,
                                            out AppLaunchResolution legacyResolution) {
            ApplicationDescriptor descriptor;
            LaunchResult failure;
            if (!TryResolveForLegacyCollection(collection, request,
                    out legacyResolution, out descriptor, out failure))
            {
                AppModelCompatibilityDiagnostics.RecordCompatibilityFailure();
                return failure;
            }

            LaunchResult modernResult;
            if (collection.TryLaunchFactoryRequest(request, out modernResult)) {
                AppModelCompatibilityDiagnostics.RecordModernTranslation();
                if (modernResult == null || !modernResult.Success) {
                    AppModelCompatibilityDiagnostics.RecordCompatibilityFailure();
                }
                return modernResult;
            }

            LaunchResult legacyResult = DispatchToLegacyBackend(collection,
                request, legacyResolution);
            if (legacyResult == null || !legacyResult.Success) {
                AppModelCompatibilityDiagnostics.RecordCompatibilityFailure();
            }
            return legacyResult;
        }

        internal static bool TryResolveForLegacyCollection(
            AppCollection collection, LaunchRequest request,
            out AppLaunchResolution legacyResolution,
            out ApplicationDescriptor descriptor, out LaunchResult failure) {
            legacyResolution = null;
            descriptor = null;
            failure = null;
            if (request == null || !request.IsValid) {
                failure = LaunchResult.Failed(LaunchErrorCode.MalformedRequest,
                    request == null ? "Launch request is null" : request.ValidationError,
                    null);
                return false;
            }
            if (request.TargetKind != LaunchRequestTargetKind.Application) {
                failure = LaunchResult.Failed(LaunchErrorCode.UnsupportedTarget,
                    "Request is not an application target", request.TargetAppId);
                return false;
            }

            string input = !string.IsNullOrEmpty(request.TargetAppId)
                ? request.TargetAppId : request.TargetNameOrAlias;
            legacyResolution = AppLaunchResolver.Resolve(input);
            if (legacyResolution.Success) {
                if (!ApplicationDescriptorRegistry.TryGetById(
                        legacyResolution.AppId, out descriptor)) {
                    failure = LaunchResult.Failed(
                        LaunchErrorCode.InitializationFailed,
                        "Application descriptor projection unavailable",
                        legacyResolution.AppId);
                    return false;
                }
                return true;
            }

            // AppCollection.Add is an intentionally retained legacy extension
            // point.  It may still dispatch a legacy-only entry by its name,
            // but unknown stable IDs never fall through to that path.
            if (string.IsNullOrEmpty(request.TargetAppId) && collection != null &&
                collection.HasLegacyAppName(request.TargetNameOrAlias)) {
                return true;
            }

            failure = LaunchResult.Failed(LaunchErrorCode.NotFound,
                legacyResolution.FailureReason ?? "No matching application", null);
            return false;
        }

        internal static LaunchResult DispatchToLegacyBackend(
            AppCollection collection, LaunchRequest request,
            AppLaunchResolution legacyResolution) {
            if (collection == null)
                return LaunchResult.Failed(LaunchErrorCode.BackendUnavailable,
                    "Application collection is unavailable", null);

            // This is the single compatibility-dispatch accounting point so
            // historical callers and explicit legacy routes are visible in
            // diagnostics without double-counting App.Load's facade.
            ApplicationFactoryRegistry.RecordCompatibilityFallback(
                legacyResolution == null ? null : legacyResolution.AppId);
            AppModelCompatibilityDiagnostics.RecordLegacyBackendInvocation(
                legacyResolution == null ? null : legacyResolution.AppId);

            string appId = legacyResolution == null ? null :
                legacyResolution.AppId;
            ApplicationDescriptor descriptor = null;
            ApplicationInstance instance;
            bool reused;
            LaunchResult failure;
            bool began;
            if (!string.IsNullOrEmpty(appId) &&
                ApplicationDescriptorRegistry.TryGetById(appId, out descriptor)) {
                began = ApplicationInstanceRegistry.TryBeginLaunch(descriptor,
                    request, out instance, out reused, out failure);
            } else {
                // Retain AppCollection.Add's legacy extension point without
                // making arbitrary legacy names descriptor identity.
                string legacyId = "gxos.legacy." +
                    (request == null ? "unknown" : request.TargetNameOrAlias);
                began = ApplicationInstanceRegistry.TryBeginLaunch(legacyId,
                    ApplicationInstancePolicy.MultiInstance, request,
                    out instance, out reused, out failure);
                appId = legacyResolution == null ? legacyId : legacyResolution.AppId;
            }
            if (!began) return failure;

            int startingWindowCount = guideXOS.GUI.WindowManager.Windows == null
                ? 0 : guideXOS.GUI.WindowManager.Windows.Count;
            bool launched = false;
            try {
                launched = collection.LoadLegacyBackend(request,
                    legacyResolution, instance);
                // This catches a GUI window created by a backend that does
                // not publish it through AppObject, including GXM GUI scripts.
                ApplicationInstanceRegistry.AttachWindowsCreatedSince(instance,
                    startingWindowCount);
            } catch {
                launched = false;
            }
            if (!launched) {
                ApplicationInstanceRegistry.FailLaunch(instance, reused,
                    "Existing C# application backend rejected the launch");
                return LaunchResult.Failed(LaunchErrorCode.InitializationFailed,
                    "Existing C# application backend rejected the launch", appId);
            }

            if (!ApplicationInstanceRegistry.TryCompleteLaunch(instance, true,
                    out failure)) {
                ApplicationInstanceRegistry.FailLaunch(instance, reused,
                    failure == null ? "Application initialization failed" :
                        failure.BoundedDiagnostic);
                return failure ?? LaunchResult.Failed(
                    LaunchErrorCode.InitializationFailed,
                    "Application initialization failed", appId);
            }
            return LaunchResult.Succeeded(appId, instance.Handle,
                LaunchActivationState.Activated);
        }
    }
}
