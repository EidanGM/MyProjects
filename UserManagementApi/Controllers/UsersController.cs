using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using UserManagementApi.Models;

namespace UserManagementApi.Controllers;

[Authorize]
[ApiController]
[Route("api/[controller]")]
public class UsersController : ControllerBase
{
    private static readonly List<User> _users = new()
    {
        new User { Id = 1, Name = "Ana", Email = "ana@example.com", Age = 22 }
    };
    private static int _nextId = 2;

    [HttpGet]
    public ActionResult<IEnumerable<User>> GetAll() => Ok(_users);

    [HttpGet("{id:int}")]
    public ActionResult<User> GetById(int id)
    {
        var user = _users.FirstOrDefault(u => u.Id == id);
        return user is null ? NotFound() : Ok(user);
    }

    [HttpPost]
    public ActionResult<User> Create([FromBody] User newUser)
    {
        newUser.Id = _nextId++;
        _users.Add(newUser);
        return CreatedAtAction(nameof(GetById), new { id = newUser.Id }, newUser);
    }

    [HttpPut("{id:int}")]
    public IActionResult Update(int id, [FromBody] User updatedUser)
    {
        var existing = _users.FirstOrDefault(u => u.Id == id);
        if (existing is null) return NotFound();

        existing.Name = updatedUser.Name;
        existing.Email = updatedUser.Email;
        existing.Age = updatedUser.Age;
        return NoContent();
    }

    [HttpDelete("{id:int}")]
    public IActionResult Delete(int id)
    {
        var existing = _users.FirstOrDefault(u => u.Id == id);
        if (existing is null) return NotFound();

        _users.Remove(existing);
        return NoContent();
    }
}