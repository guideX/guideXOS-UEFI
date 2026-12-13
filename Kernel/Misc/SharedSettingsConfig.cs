namespace guideXOS.Misc {
    /// <summary>
    /// Updates guideXOS-owned key/value lines while retaining comments and
    /// settings owned by other components in the same configuration file.
    /// </summary>
    internal static class SharedSettingsConfig {
        internal static string Update(string content, string[] keys,
                                      string[] values) {
            if (keys == null || values == null || keys.Length != values.Length)
                return content ?? string.Empty;

            if (string.IsNullOrEmpty(content))
                content = "# guideXOS Configuration\n";

            bool[] emitted = new bool[keys.Length];
            int extraCapacity = 4;
            for (int i = 0; i < keys.Length; i++) {
                if (keys[i] != null) extraCapacity += keys[i].Length;
                if (values[i] != null) extraCapacity += values[i].Length;
                extraCapacity += 2;
            }
            TextBuffer updated = new TextBuffer(content.Length + extraCapacity);
            int lineStart = 0;
            while (lineStart < content.Length) {
                int lineEnd = lineStart;
                while (lineEnd < content.Length && content[lineEnd] != '\r' &&
                        content[lineEnd] != '\n') lineEnd++;

                int lineLength = lineEnd - lineStart;
                int separator = -1;
                for (int i = lineStart; i < lineEnd; i++) {
                    if (content[i] == '=') {
                        separator = i;
                        break;
                    }
                }

                int settingIndex = separator < 0 ? -1 : FindKey(keys,
                    content, lineStart, separator - lineStart);
                if (settingIndex < 0) {
                    updated.Append(content, lineStart, lineLength);
                    AppendLineEnding(updated, content, lineEnd);
                } else if (!emitted[settingIndex]) {
                    updated.Append(keys[settingIndex]);
                    updated.Append('=');
                    updated.Append(values[settingIndex]);
                    AppendLineEnding(updated, content, lineEnd);
                    emitted[settingIndex] = true;
                }

                lineStart = lineEnd;
                if (lineStart < content.Length) {
                    if (content[lineStart] == '\r' &&
                            lineStart + 1 < content.Length &&
                            content[lineStart + 1] == '\n') lineStart += 2;
                    else lineStart++;
                }
            }

            for (int i = 0; i < keys.Length; i++) {
                if (emitted[i]) continue;
                if (updated.Length > 0 && updated[updated.Length - 1] != '\n' &&
                        updated[updated.Length - 1] != '\r') updated.Append('\n');
                updated.Append(keys[i]);
                updated.Append('=');
                updated.Append(values[i]);
                updated.Append('\n');
            }
            return updated.BuildString();
        }

        private static int FindKey(string[] keys, string content, int start,
                                   int length) {
            for (int keyIndex = 0; keyIndex < keys.Length; keyIndex++) {
                string key = keys[keyIndex];
                if (key == null || key.Length != length) continue;
                bool matches = true;
                for (int i = 0; i < length; i++) {
                    if (content[start + i] != key[i]) {
                        matches = false;
                        break;
                    }
                }
                if (matches) return keyIndex;
            }
            return -1;
        }

        private static void AppendLineEnding(TextBuffer updated,
                                             string content, int lineEnd) {
            if (lineEnd >= content.Length) return;
            if (content[lineEnd] == '\r') {
                updated.Append('\r');
                if (lineEnd + 1 < content.Length &&
                        content[lineEnd + 1] == '\n') updated.Append('\n');
            } else {
                updated.Append('\n');
            }
        }

        private sealed class TextBuffer {
            private char[] _characters;
            private int _length;

            internal int Length => _length;
            internal char this[int index] => _characters[index];

            internal TextBuffer(int capacity) {
                if (capacity < 1) capacity = 1;
                _characters = new char[capacity];
                _length = 0;
            }

            internal void Append(char value) {
                EnsureCapacity(1);
                _characters[_length++] = value;
            }

            internal void Append(string value) {
                if (value == null) return;
                Append(value, 0, value.Length);
            }

            internal void Append(string value, int start, int length) {
                if (value == null || length <= 0) return;
                EnsureCapacity(length);
                for (int i = 0; i < length; i++)
                    _characters[_length++] = value[start + i];
            }

            internal string BuildString() =>
                new string(_characters, 0, _length);

            private void EnsureCapacity(int additional) {
                if (_length <= _characters.Length - additional) return;
                int capacity = _characters.Length * 2;
                while (capacity < _length + additional) capacity *= 2;
                char[] expanded = new char[capacity];
                for (int i = 0; i < _length; i++)
                    expanded[i] = _characters[i];
                _characters = expanded;
            }
        }
    }
}
