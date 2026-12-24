// The shape that failed: a class declares a method whose name is also a class
// of the game, and another method calls it without a receiver, as a whole
// statement. It compiled with no error or warning, and the method never ran.
class FX_Autopilot
{
    protected float m_PhaseTime;

    protected void FX_Step(float dt)
    {
        m_PhaseTime = m_PhaseTime + dt;
    }

    void Tick(float dt)
    {
        FX_Step(dt);
    }
}
