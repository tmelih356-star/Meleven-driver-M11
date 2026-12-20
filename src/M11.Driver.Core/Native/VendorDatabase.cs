namespace M11.Driver.Core.Native;

public static class VendorDatabase
{
    private static readonly Dictionary<string, string> Vendors = new(StringComparer.OrdinalIgnoreCase)
    {
        ["046D"] = "Logitech",
        ["1532"] = "Razer",
        ["1038"] = "SteelSeries",
        ["1B1C"] = "Corsair",
        ["0951"] = "HyperX / Kingston",
        ["03F0"] = "HP / HyperX",
        ["0B05"] = "ASUS ROG",
        ["045E"] = "Microsoft",
        ["054C"] = "Sony",
        ["05AC"] = "Apple",
        ["1E7D"] = "ROCCAT",
        ["258A"] = "Sino Wealth / Glorious",
        ["320F"] = "Glorious / Keychron",
        ["3434"] = "Keychron",
        ["31E3"] = "Wooting",
        ["3710"] = "Pulsar Gaming Gears",
        ["373B"] = "Lamzu",
        ["3554"] = "VXE / VGN / ATK",
        ["25A7"] = "Areson / Attack Shark",
        ["046A"] = "Cherry",
        ["2516"] = "Cooler Master",
        ["12CF"] = "Cougar",
        ["24AE"] = "Rapoo",
        ["1EA7"] = "Sharkoon",
        ["04D9"] = "Holtek",
        ["093A"] = "PixArt Imaging",
        ["30FA"] = "Instant Microelectronics",
        ["1BCF"] = "Sunplus / Gaming Mouse",
        ["0458"] = "Genius",
        ["1395"] = "Sennheiser / EPOS",
        ["0BDA"] = "Realtek",
        ["0D8C"] = "C-Media Audio",
        ["1235"] = "Focusrite",
        ["0ECB"] = "JBL / Harman",
        ["041E"] = "Creative Labs",
        ["1462"] = "MSI",
        ["1044"] = "Gigabyte",
        ["057E"] = "Nintendo",
        ["28DE"] = "Valve",
        ["2DC8"] = "8BitDo",
        ["04F2"] = "Chicony",
        ["17EF"] = "Lenovo",
        ["413C"] = "Dell",
        ["04E8"] = "Samsung",
        ["262A"] = "Savitech Audio",
        ["18D1"] = "Google",
        ["2B89"] = "Fifine Audio",
        ["2F24"] = "Rampage / Gamepower",
        ["1A2C"] = "Semico Keyboard",
        ["0C45"] = "Microdia / Redragon",
        ["3151"] = "YICHIP / Royal Kludge"
    };

    public static string? ResolveVendor(string vendorId)
    {
        if (string.IsNullOrWhiteSpace(vendorId))
            return null;

        return Vendors.TryGetValue(vendorId.Trim(), out var name) ? name : null;
    }
}
