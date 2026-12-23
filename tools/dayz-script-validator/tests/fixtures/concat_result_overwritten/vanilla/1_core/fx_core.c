// Minimal stand-in for Bohemia's vanilla tree: only what the fixtures name.
// Not real declarations, only their shape.
class Class
{
}

class Managed
{
}

class FX_Names
{
    static string Of(string text)
    {
        return "<" + text + ">";
    }

    string Dump()
    {
        return Of("dump");
    }

    static proto string Native(string text);
}

// A function outside every class.
string FX_Global(string text)
{
    return text;
}
