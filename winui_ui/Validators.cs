using System;

namespace AIWorkflowCenter.WinUI;

/// <summary>Shared input validation helpers.</summary>
public static class Validators
{
    /// <summary>
    /// Validates a user-supplied name for output files: 1-64 chars,
    /// letters, digits, spaces, hyphens and underscores only.
    /// </summary>
    public static bool IsValidName(string name)
    {
        if (name.Length == 0 || name.Length > 64)
        {
            return false;
        }
        foreach (var c in name)
        {
            if (!char.IsLetterOrDigit(c) && c != '-' && c != '_' && c != ' ')
            {
                return false;
            }
        }
        return true;
    }
}
