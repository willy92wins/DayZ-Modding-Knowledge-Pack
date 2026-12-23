// The two sums measured wrong on a DayZDiag 1.30.164484 server, 2026-12-22.
// Each one should give [a][b][z].
class FX_Text
{
    static string One(string text)
    {
        return "[" + text + "]";
    }

    // Two more calls to the function the caller is adding, in one sum.
    static string SameInside(string text)
    {
        return One(text) + One("z");
    }

    // The same two calls, each in its own statement.
    static string SplitInside(string text)
    {
        string first = One(text);
        string second = One("z");
        return first + second;
    }

    static void Run()
    {
        string got = One("a") + SameInside("b");
        Print(got);  // [b][b][z]
        got = One("a") + SplitInside("b");
        Print(got);  // [z][b][z]
    }
}
