using System;
using System.Collections;
using System.IO;
using UnityEngine;

/// <summary>Platformer movement that picks the matching sprite animation for each state.</summary>
[RequireComponent(typeof(Rigidbody2D), typeof(BoxCollider2D))]
public class SlimeController : MonoBehaviour
{
    public float moveSpeed = 4.5f;
    public float jumpSpeed = 11f;
    public float gravity = 30f;
    public float dashSpeed = 12f;

    const float JumpStartTime = 3f / 24f;
    const float LandTime = 6f / 18f;
    const float DashTime = 6f / 20f;
    const float HurtTime = 5f / 14f;

    Rigidbody2D body;
    BoxCollider2D box;
    Animator animator;
    SpriteRenderer view;

    Vector3 spawn;
    string current = "";
    float move, actionTimer;
    bool jumpQueued, jumpHeld, grounded, dead;
    enum Action { None, JumpStart, Land, Dash, Hurt }
    Action action;
    int facing = 1;

    void Awake()
    {
        body = GetComponent<Rigidbody2D>();
        box = GetComponent<BoxCollider2D>();
        animator = GetComponentInChildren<Animator>();
        view = GetComponentInChildren<SpriteRenderer>();
        spawn = transform.position;
        Application.targetFrameRate = 60;
    }

    void Start()
    {
        // "-captureDir <path>" plays a scripted run and saves screenshots (used for QA).
        var args = Environment.GetCommandLineArgs();
        int i = Array.IndexOf(args, "-captureDir");
        if (i >= 0 && i + 1 < args.Length) StartCoroutine(Capture(args[i + 1]));
    }

    bool scripted;

    void Update()
    {
        if (!scripted)
        {
            move = 0;
            if (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.LeftArrow)) move -= 1;
            if (Input.GetKey(KeyCode.D) || Input.GetKey(KeyCode.RightArrow)) move += 1;
            jumpHeld = Input.GetKey(KeyCode.Space) || Input.GetKey(KeyCode.W) || Input.GetKey(KeyCode.UpArrow);
            if (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.W) || Input.GetKeyDown(KeyCode.UpArrow)) Jump();
            if (Input.GetKeyDown(KeyCode.LeftShift) || Input.GetKeyDown(KeyCode.RightShift) || Input.GetKeyDown(KeyCode.J)) Dash();
            if (Input.GetKeyDown(KeyCode.H)) Hurt();
            if (Input.GetKeyDown(KeyCode.K)) Die();
            if (Input.GetKeyDown(KeyCode.R)) Respawn();
            if (Input.GetKeyDown(KeyCode.Escape)) Application.Quit();
        }
        Animate();
    }

    public void Jump()
    {
        if (!dead && grounded && action != Action.JumpStart && action != Action.Hurt) Begin(Action.JumpStart, JumpStartTime);
    }

    public void Dash() { if (!dead && action != Action.Dash && action != Action.Hurt) Begin(Action.Dash, DashTime); }

    public void Hurt() { if (!dead) Begin(Action.Hurt, HurtTime); }

    public void Die() { dead = true; action = Action.None; }

    public void Respawn()
    {
        dead = false;
        action = Action.None;
        current = "";
        body.position = spawn;
        transform.position = spawn;
        body.linearVelocity = Vector2.zero;
    }

    void Begin(Action a, float time)
    {
        action = a;
        actionTimer = time;
        current = ""; // restart the clip even if it was just played
    }

    void FixedUpdate()
    {
        bool wasGrounded = grounded;
        var b = box.bounds;
        var v = body.linearVelocity;
        grounded = false;
        if (v.y <= 0.05f)
        {
            foreach (var hit in Physics2D.BoxCastAll(b.center, new Vector2(b.size.x * 0.92f, b.size.y), 0, Vector2.down, 0.06f))
                if (hit.collider != box && hit.normal.y > 0.5f) grounded = true;
        }

        if (action != Action.None)
        {
            actionTimer -= Time.fixedDeltaTime;
            if (actionTimer <= 0)
            {
                if (action == Action.JumpStart) { v.y = jumpSpeed; grounded = false; jumpQueued = true; }
                action = Action.None;
            }
        }

        if (grounded && !wasGrounded && !dead && action == Action.None) Begin(Action.Land, LandTime);

        if (move != 0 && !dead && action != Action.Dash && action != Action.Hurt) facing = move > 0 ? 1 : -1;

        float target = dead ? 0 : move * moveSpeed;
        if (action == Action.JumpStart) target *= 0.4f;
        if (action == Action.Hurt) target = -facing * 3f;
        v.x = action == Action.Dash ? facing * dashSpeed : target;

        // Short hop when the jump key is released early.
        float g = gravity * (v.y > 0 && !jumpHeld && !scripted ? 2f : 1f);
        if (action == Action.Dash && !grounded) v.y = 0;
        else if (!jumpQueued) v.y = Mathf.Max(v.y - g * Time.fixedDeltaTime, -18f);
        jumpQueued = false;
        body.linearVelocity = v;
    }

    void Animate()
    {
        view.flipX = facing < 0;
        float vy = body.linearVelocity.y;
        string next;
        if (dead) next = "death";
        else if (action == Action.Hurt) next = "hurt";
        else if (action == Action.Dash) next = "dash";
        else if (action == Action.JumpStart) next = "jump_start";
        else if (!grounded && vy > 3f) next = "jump_rise";
        else if (!grounded && vy > -3f) next = "jump_apex";
        else if (!grounded) next = "jump_fall";
        else if (move != 0) next = "move"; // moving cancels the landing
        else if (action == Action.Land) next = "land";
        else next = "idle";

        if (next == current) return;
        current = next;
        animator.Play(next, 0, 0f);
    }

    void OnGUI()
    {
        float s = Screen.height / 720f;
        GUI.matrix = Matrix4x4.Scale(new Vector3(s, s, 1));
        var style = new GUIStyle(GUI.skin.label) { fontSize = 20 };
        style.normal.textColor = Color.white;
        GUI.Label(new Rect(20, 14, 1200, 30), "Move: A/D or arrows    Jump: Space/W    Dash: Shift/J    Hurt: H    Die: K    Respawn: R    Quit: Esc", style);
        GUI.Label(new Rect(20, 44, 600, 30), "Animation: " + current, style);
    }

    IEnumerator Capture(string dir)
    {
        Directory.CreateDirectory(dir);
        scripted = true;
        IEnumerator Shot(string name, float wait)
        {
            yield return new WaitForSeconds(wait);
            yield return new WaitForEndOfFrame();
            ScreenCapture.CaptureScreenshot(Path.Combine(dir, name + ".png"));
            Debug.Log($"[capture] {name} anim={current} pos={body.position} grounded={grounded}");
        }
        yield return Shot("1_idle", 1.5f);
        move = 1; yield return Shot("2_move", 0.5f);
        move = 0; yield return new WaitForSeconds(0.6f);
        jumpHeld = true; Jump(); yield return Shot("3_rise", 0.22f);
        yield return Shot("4_fall", 0.45f);
        yield return new WaitForSeconds(0.8f);
        Dash(); yield return Shot("5_dash", 0.12f);
        yield return new WaitForSeconds(0.6f);
        Hurt(); yield return Shot("6_hurt", 0.1f);
        yield return new WaitForSeconds(0.6f);
        Die(); yield return Shot("7_death", 1.2f);
        Respawn(); yield return Shot("8_respawn", 0.8f);
        yield return new WaitForSeconds(0.3f);
        Application.Quit();
    }
}
