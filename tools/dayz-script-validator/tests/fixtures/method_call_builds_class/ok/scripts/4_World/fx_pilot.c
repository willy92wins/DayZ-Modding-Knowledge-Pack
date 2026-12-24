// Calls of a method named like a class, none of them a call without a
// receiver of the class's own method: what the rule must not report.
class FX_Pilot
{
    protected float m_PhaseTime;

    protected void FX_Step(float dt)
    {
        m_PhaseTime = m_PhaseTime + dt;
    }

    void Tick(float dt)
    {
        this.FX_Step(dt);
        FX_Step phase = new FX_Step();
        if (phase)
            phase = null;
    }

    // FX_LateClass is only declared in 5_Mission, which this module cannot see.
    protected void FX_LateClass(float dt)
    {
        m_PhaseTime = dt;
    }

    void Later(float dt)
    {
        FX_LateClass(dt);
    }

    // A method the class does not have: the name is only a class.
    void Build(float dt)
    {
        FX_Pair(dt);
    }
}
