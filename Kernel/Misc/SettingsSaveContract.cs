using guideXOS.FS;

namespace guideXOS.Misc {
    internal delegate FatOperationResult SettingsSaveOperation();

    internal enum SettingsSaveState : byte {
        Saved,
        LiveMode,
        ReadFailed,
        WriteFailed,
        WriteException,
        SyncUnavailable,
        SyncFailed,
        SyncException,
        SerializationFailed
    }

    /// <summary>Result shown to users after one settings save attempt.</summary>
    internal sealed class SettingsSaveResult {
        internal SettingsSaveState State { get; private set; }
        internal FatOperationResult OperationResult { get; private set; }
        internal bool Succeeded => State == SettingsSaveState.Saved;
        internal bool IsError => !Succeeded;
        internal bool WriteCompleted => Succeeded ||
            State == SettingsSaveState.SyncUnavailable ||
            State == SettingsSaveState.SyncFailed ||
            State == SettingsSaveState.SyncException;

        internal SettingsSaveResult(SettingsSaveState state,
                                    FatOperationResult operationResult) {
            State = state;
            OperationResult = operationResult;
        }

        internal string UserMessage {
            get {
                switch (State) {
                    case SettingsSaveState.Saved:
                        return "Settings saved and storage sync completed. Reboot restoration is unverified.";
                    case SettingsSaveState.LiveMode:
                        return "Settings remain session-only in LiveMode.";
                    case SettingsSaveState.ReadFailed:
                        return "Settings were not saved because the existing configuration could not be read (" + OperationResult.ToString() + ").";
                    case SettingsSaveState.WriteFailed:
                        return "Settings were not saved (" + OperationResult.ToString() + ").";
                    case SettingsSaveState.WriteException:
                        return "Settings were not saved because the storage write raised an error.";
                    case SettingsSaveState.SyncUnavailable:
                        return "The settings write completed, but storage sync is unsupported; persistence is unconfirmed.";
                    case SettingsSaveState.SyncFailed:
                        return "The settings write completed, but storage sync failed (" + OperationResult.ToString() + "); persistence is unconfirmed.";
                    case SettingsSaveState.SyncException:
                        return "The settings write completed, but storage sync raised an error; persistence is unconfirmed.";
                    default:
                        return "Settings were not saved because serialization failed.";
                }
            }
        }
    }

    /// <summary>
    /// Enforces the existing FileSystem write and sync result contract. A
    /// successful write alone is deliberately not reported as a saved result.
    /// </summary>
    internal static class SettingsSaveContract {
        internal static bool IsAvailable(bool liveMode) => !liveMode;

        internal static SettingsSaveResult Save(SettingsSaveOperation write,
                SettingsSaveOperation sync) {
            if (write == null) return Result(SettingsSaveState.WriteFailed,
                FatOperationResult.NotMounted);

            FatOperationResult writeResult;
            try {
                writeResult = write();
            } catch {
                return Result(SettingsSaveState.WriteException,
                    FatOperationResult.WriteFailure);
            }
            if (writeResult != FatOperationResult.Success)
                return Result(SettingsSaveState.WriteFailed, writeResult);
            if (sync == null)
                return Result(SettingsSaveState.SyncUnavailable,
                    FatOperationResult.Unsupported);

            FatOperationResult syncResult;
            try {
                syncResult = sync();
            } catch {
                return Result(SettingsSaveState.SyncException,
                    FatOperationResult.FlushFailure);
            }
            if (syncResult == FatOperationResult.Success)
                return Result(SettingsSaveState.Saved, syncResult);
            if (syncResult == FatOperationResult.Unsupported ||
                    syncResult == FatOperationResult.FlushUnsupported)
                return Result(SettingsSaveState.SyncUnavailable, syncResult);
            return Result(SettingsSaveState.SyncFailed, syncResult);
        }

        internal static SettingsSaveResult ReadFailed(
                FatOperationResult result) =>
            Result(SettingsSaveState.ReadFailed, result);

        internal static SettingsSaveResult LiveMode() =>
            Result(SettingsSaveState.LiveMode, FatOperationResult.Unsupported);

        internal static SettingsSaveResult SerializationFailed() =>
            Result(SettingsSaveState.SerializationFailed,
                FatOperationResult.WriteFailure);

        private static SettingsSaveResult Result(SettingsSaveState state,
                FatOperationResult operationResult) =>
            new SettingsSaveResult(state, operationResult);
    }
}
