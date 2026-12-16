using UnityEngine;

public class FollowCamera : MonoBehaviour
{
    public Transform target;

    void LateUpdate()
    {
        if (!target) return;
        var p = transform.position;
        var goal = new Vector3(Mathf.Clamp(target.position.x, -14f, 14f), Mathf.Max(target.position.y + 1.5f, 2.5f), p.z);
        transform.position = Vector3.Lerp(p, goal, 1f - Mathf.Exp(-6f * Time.deltaTime));
    }
}
