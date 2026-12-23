// The sums measured right on a DayZDiag 1.30.164484 server, 2026-12-22, with
// the functions of the bad ones.
class FX_Text
{
    static string One(string text)
    {
        return "[" + text + "]";
    }

    static string Two(string text)
    {
        return "<" + text + ">";
    }

    static string SameInside(string text)
    {
        return One(text) + One("z");
    }

    // Two calls, to a function the caller is not adding.
    static string OtherInside(string text)
    {
        return Two(text) + Two("z");
    }

    static void Run()
    {
        // The same function twice, and nothing calls it inside.
        string got = One("a") + One("b");
        Print(got);  // [a][b]

        got = One("a") + OtherInside("b");
        Print(got);  // [a]<b><z>

        // The first text kept in a variable.
        got = One("a");
        got = got + SameInside("b");
        Print(got);  // [a][b][z]

        // The second text kept in a variable.
        string tail = SameInside("b");
        got = One("a") + tail;
        Print(got);  // [a][b][z]

        // The bad sum where it is no code: got = One("a") + SameInside("b");
        Print("One(a) + SameInside(b)");
    }
}
