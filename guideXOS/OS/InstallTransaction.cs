namespace guideXOS.OS {
    internal enum InstallTransactionResult : byte {
        Success = 0,
        IdentityChanged = 1,
        JournalFailure = 2,
        GptFailure = 3,
        FilesystemFailure = 4,
        DirectoryFailure = 5,
        CopyFailure = 6,
        ConfigurationFailure = 7,
        MarkerFailure = 8,
        FinalVerificationFailure = 9,
        CommitFailure = 10
    }

    /// <summary>Storage-independent durable phase order used by installer and fault tests.</summary>
    internal interface IInstallTransactionOperations {
        bool TargetCurrent();
        bool BeginOrResume();
        bool CreatePartitions();
        bool FormatFilesystems();
        bool CreateDirectories();
        bool CopyAsset(int index);
        bool WriteConfiguration();
        bool WriteCompletionMarkers();
        bool VerifyFinalState();
        bool Commit();
    }

    internal static class InstallTransaction {
        private static bool Current<TOperations>(ref TOperations operations)
                where TOperations : struct, IInstallTransactionOperations => operations.TargetCurrent();

        internal static InstallTransactionResult Run<TOperations>(ref TOperations operations)
                where TOperations : struct, IInstallTransactionOperations {
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.BeginOrResume()) return InstallTransactionResult.JournalFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.CreatePartitions()) return InstallTransactionResult.GptFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.FormatFilesystems()) return InstallTransactionResult.FilesystemFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.CreateDirectories()) return InstallTransactionResult.DirectoryFailure;
            for (int i=0; i<3; i++) {
                if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
                if (!operations.CopyAsset(i)) return InstallTransactionResult.CopyFailure;
            }
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.WriteConfiguration()) return InstallTransactionResult.ConfigurationFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.WriteCompletionMarkers()) return InstallTransactionResult.MarkerFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.VerifyFinalState()) return InstallTransactionResult.FinalVerificationFailure;
            if (!Current(ref operations)) return InstallTransactionResult.IdentityChanged;
            if (!operations.Commit()) return InstallTransactionResult.CommitFailure;
            return InstallTransactionResult.Success;
        }

        internal static string Describe(InstallTransactionResult result) {
            switch (result) {
                case InstallTransactionResult.IdentityChanged: return "Target identity changed after confirmation.";
                case InstallTransactionResult.JournalFailure: return "Could not durably start or resume the installation.";
                case InstallTransactionResult.GptFailure: return "GPT write, flush or verification failed.";
                case InstallTransactionResult.FilesystemFailure: return "Filesystem format or mount failed.";
                case InstallTransactionResult.DirectoryFailure: return "Directory creation failed.";
                case InstallTransactionResult.CopyFailure: return "Boot file copy, sync or verification failed.";
                case InstallTransactionResult.ConfigurationFailure: return "Root configuration write, sync or verification failed.";
                case InstallTransactionResult.MarkerFailure: return "Completion record write, sync or verification failed.";
                case InstallTransactionResult.FinalVerificationFailure: return "Final GPT verification or flush failed.";
                case InstallTransactionResult.CommitFailure: return "Installation commit record could not be synchronized.";
                default: return "Installation verified and flushed.";
            }
        }
    }
}
