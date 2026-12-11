namespace guideXOS.OS {
    public enum ApplicationFileDialogOutcome {
        Selected = 0,
        Cancelled,
        BackendFailure
    }

    /// <summary>
    /// Bounded result for an open or save file request.  A selected path is a
    /// serializable value; no FileInfo, dialog, callback, or Window crosses
    /// the application service boundary.
    /// </summary>
    public sealed class ApplicationFileDialogResult {
        public const int MaxSelectedPathLength = 1024;

        private ApplicationFileDialogResult(
                ApplicationFileDialogOutcome outcome, string selectedPath) {
            Outcome = outcome;
            string borrowedPath = selectedPath ?? string.Empty;
            IsValid = IsValidOutcome(outcome) &&
                ApplicationServiceContext.IsBoundedText(
                    borrowedPath, MaxSelectedPathLength, outcome !=
                        ApplicationFileDialogOutcome.Selected);
            // The UI dialog disposes its temporary path immediately after the
            // completion callback returns. Keep an owned copy in the service
            // result so the observing application receives a live value.
            SelectedPath = IsValid ? CopyPath(borrowedPath) : string.Empty;
        }

        public ApplicationFileDialogOutcome Outcome { get; private set; }
        public string SelectedPath { get; private set; }
        public bool IsValid { get; private set; }

        internal static ApplicationFileDialogResult From(
                ApplicationFileDialogOutcome outcome, string selectedPath) {
            return new ApplicationFileDialogResult(outcome, selectedPath);
        }

        private static string CopyPath(string source) {
            if (string.IsNullOrEmpty(source)) return string.Empty;
            char[] characters = new char[source.Length];
            for (int i = 0; i < characters.Length; i++)
                characters[i] = source[i];
            return new string(characters);
        }

        private static bool IsValidOutcome(ApplicationFileDialogOutcome outcome) {
            return outcome == ApplicationFileDialogOutcome.Selected ||
                   outcome == ApplicationFileDialogOutcome.Cancelled ||
                   outcome == ApplicationFileDialogOutcome.BackendFailure;
        }
    }

    public abstract class ApplicationOpenFileService {
        public abstract ApplicationServiceResult<ApplicationServiceRequestHandle>
            Begin(ApplicationServiceContext context, OpenFileRequest request);

        public abstract ApplicationServiceResult<
                ApplicationServiceRequestStatus<ApplicationFileDialogResult>>
            Observe(ApplicationServiceContext context,
                ApplicationServiceRequestHandle handle);

        public abstract ApplicationServiceResult Cancel(
            ApplicationServiceContext context,
            ApplicationServiceRequestHandle handle);
    }

    public abstract class ApplicationSaveFileService {
        public abstract ApplicationServiceResult<ApplicationServiceRequestHandle>
            Begin(ApplicationServiceContext context, SaveFileRequest request);

        public abstract ApplicationServiceResult<
                ApplicationServiceRequestStatus<ApplicationFileDialogResult>>
            Observe(ApplicationServiceContext context,
                ApplicationServiceRequestHandle handle);

        public abstract ApplicationServiceResult Cancel(
            ApplicationServiceContext context,
            ApplicationServiceRequestHandle handle);
    }
}
