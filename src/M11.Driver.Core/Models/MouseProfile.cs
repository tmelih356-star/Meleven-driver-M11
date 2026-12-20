namespace M11.Driver.Core.Models;

public sealed class MouseProfile
{
    public string Id { get; set; } = Guid.NewGuid().ToString("N");
    public string Name { get; set; } = "Varsayılan";
    public string Description { get; set; } = string.Empty;
    public MouseSettings Settings { get; set; } = new();
    public List<MouseMacro> Macros { get; set; } = new();
}
