// Minimal stand-in for Bohemia's vanilla tree: only what the fixtures name.
// Not real declarations, only their shape.
class Class
{
}

class Managed
{
}

enum EFX_Stage
{
    Setup,
    Main,
    TearDown
}

typedef array<int> TFX_List;

/*
 * A block comment before the class below, with line ends in it, as vanilla
 * writes its documentation: the line a finding reports is that of the file,
 * and a class that only a comment spells (class FX_Hidden) is no class.
 */
// The shape of the game's Step (2_gamelib/tests/testingframework.c:125-133 of
// 1.30.164423): a class whose constructor takes one parameter with a default.
class FX_Step
{
    EFX_Stage Stage;

    void FX_Step(EFX_Stage stage = EFX_Stage.Main)
    {
        Stage = stage;
    }
}

// A class whose constructor takes two parameters, the second with a default.
class FX_Pair
{
    void FX_Pair(int a, int b = 2)
    {
    }
}

// A class with no constructor of its own.
class FX_Bare
{
    int Value;
}

// A template, so not a plain class.
class FX_Box<Class T>
{
}

// A class whose destructor sits beside its constructor, as ParticleProperties
// of the game (3_game/particles/particlemanager/particlesource.c:68-86 of
// 1.30.164423): the destructor is no constructor.
class FX_Owned
{
    void FX_Owned(int a, int b = 2)
    {
    }

    void ~FX_Owned()
    {
    }
}
