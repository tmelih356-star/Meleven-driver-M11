using System.Globalization;
using System.Windows;
using System.Windows.Media;

namespace M11.Driver.App.Controls;

public sealed class PollingRateChart : FrameworkElement
{
    private readonly List<int> _samples = new(120);
    private const int MaxSamples = 90;

    private static readonly Brush BackgroundBrush = new SolidColorBrush(Color.FromRgb(12, 16, 26));
    private static readonly Pen GridPen = new(new SolidColorBrush(Color.FromArgb(40, 148, 163, 184)), 1);
    private static readonly Pen LinePen = new(new SolidColorBrush(Color.FromRgb(0, 229, 160)), 2.2)
    {
        LineJoin = PenLineJoin.Round,
        StartLineCap = PenLineCap.Round,
        EndLineCap = PenLineCap.Round
    };
    private static readonly Brush LabelBrush = new SolidColorBrush(Color.FromRgb(148, 163, 184));
    private static readonly Typeface LabelTypeface = new("Segoe UI");

    static PollingRateChart()
    {
        BackgroundBrush.Freeze();
        GridPen.Freeze();
        LinePen.Freeze();
        LabelBrush.Freeze();
    }

    public void PushSample(int hz)
    {
        _samples.Add(Math.Max(0, hz));
        if (_samples.Count > MaxSamples)
            _samples.RemoveAt(0);

        InvalidateVisual();
    }

    public void Clear()
    {
        _samples.Clear();
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc)
    {
        double w = ActualWidth;
        double h = ActualHeight;
        if (w <= 4 || h <= 4)
            return;

        dc.DrawRoundedRectangle(BackgroundBrush, null, new Rect(0, 0, w, h), 10, 10);

        int maxVal = Math.Max(1000, _samples.Count > 0 ? _samples.Max() : 1000);
        // Round ceiling cleanly to standard polling rate steps
        maxVal = maxVal switch
        {
            <= 500 => 500,
            <= 1000 => 1000,
            <= 2000 => 2000,
            <= 4000 => 4000,
            _ => 8000
        };

        const double padLeft = 48;
        const double padRight = 14;
        const double padTop = 14;
        const double padBottom = 16;
        double plotW = Math.Max(1, w - padLeft - padRight);
        double plotH = Math.Max(1, h - padTop - padBottom);

        // Horizontal grid lines & Y labels
        double dpi = VisualTreeHelper.GetDpi(this).PixelsPerDip;
        for (int i = 0; i <= 4; i++)
        {
            double frac = i / 4.0;
            double y = padTop + plotH * (1.0 - frac);
            dc.DrawLine(GridPen, new Point(padLeft, y), new Point(w - padRight, y));

            int tickVal = (int)(maxVal * frac);
            var text = new FormattedText(
                $"{tickVal}",
                CultureInfo.InvariantCulture,
                FlowDirection.LeftToRight,
                LabelTypeface,
                10,
                LabelBrush,
                dpi);

            dc.DrawText(text, new Point(8, y - text.Height / 2));
        }

        if (_samples.Count < 2)
            return;

        var lineGeo = new StreamGeometry();
        var fillGeo = new StreamGeometry();

        double stepX = plotW / (MaxSamples - 1);
        double startX = padLeft + (MaxSamples - _samples.Count) * stepX;

        using (var lctx = lineGeo.Open())
        using (var fctx = fillGeo.Open())
        {
            double firstY = padTop + plotH * (1.0 - Math.Min(1.0, (double)_samples[0] / maxVal));
            var firstPt = new Point(startX, firstY);

            lctx.BeginFigure(firstPt, isFilled: false, isClosed: false);
            fctx.BeginFigure(new Point(startX, padTop + plotH), isFilled: true, isClosed: true);
            fctx.LineTo(firstPt, isStroked: false, isSmoothJoin: false);

            for (int i = 1; i < _samples.Count; i++)
            {
                double x = startX + i * stepX;
                double y = padTop + plotH * (1.0 - Math.Min(1.0, (double)_samples[i] / maxVal));
                var pt = new Point(x, y);
                lctx.LineTo(pt, isStroked: true, isSmoothJoin: true);
                fctx.LineTo(pt, isStroked: false, isSmoothJoin: true);
            }

            double lastX = startX + (_samples.Count - 1) * stepX;
            fctx.LineTo(new Point(lastX, padTop + plotH), isStroked: false, isSmoothJoin: false);
        }

        lineGeo.Freeze();
        fillGeo.Freeze();

        var fillBrush = new LinearGradientBrush(
            Color.FromArgb(90, 0, 229, 160),
            Color.FromArgb(4, 0, 229, 160),
            90);
        fillBrush.Freeze();

        dc.DrawGeometry(fillBrush, null, fillGeo);
        dc.DrawGeometry(null, LinePen, lineGeo);
    }
}
