// The shape the failure was found in, on the same build: a mod's event log.
// The line came out without its "uid" and with "group" twice.
class FX_EventLog
{
    protected static string TextField(string name, string value)
    {
        return ",\"" + name + "\":\"" + value + "\"";
    }

    protected string GroupFields(string groupID, string by)
    {
        return TextField("group", groupID) + TextField("by", by);
    }

    string MemberAdded(string groupID, string uid)
    {
        string fields = TextField("uid", uid) + GroupFields(groupID, uid);
        return "{\"event\":\"member_added\"" + fields + "}";
    }
}
