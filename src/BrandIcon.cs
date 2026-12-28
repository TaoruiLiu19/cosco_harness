using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

// Pack the graphic part of the existing 400 x 60 bilingual mark into Windows icon sizes.
static class BrandIcon
{
    static byte[] Frame(Bitmap logo, int n)
    {
        using (var image = new Bitmap(n,n,PixelFormat.Format32bppArgb))
        using (var g = Graphics.FromImage(image))
        using (var stream = new MemoryStream())
        using (var output = new BinaryWriter(stream)) {
            g.Clear(Color.White);
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            int h = (int)Math.Round(n*60.0/90);
            g.DrawImage(logo,new Rectangle(0,(n-h)/2,n,h),new Rectangle(8,0,90,60),GraphicsUnit.Pixel);
            int row = ((n+31)/32)*4;
            var mask = new byte[row*n];
            output.Write(40); output.Write(n); output.Write(2*n);
            output.Write((short)1); output.Write((short)32);
            output.Write(0); output.Write(n*n*4); output.Write(new byte[16]);
            for (int y=n-1; y>=0; y--)
                for(int x=0; x<n; x++){
                    double r=n*0.18;
                    double dx=Math.Max(0,r-Math.Min(x,n-1-x)-0.5);
                    double dy=Math.Max(0,r-Math.Min(y,n-1-y)-0.5);
                    bool outside=dx*dx+dy*dy>r*r;
                    if(outside) mask[(n-1-y)*row+x/8]|=(byte)(128>>(x%8));
                    output.Write(outside?0:image.GetPixel(x,y).ToArgb());
                }
            output.Write(mask);
            return stream.ToArray();
        }
    }
    static void Main()
    {
        int[] sizes={16,20,24,32,40,48,64,128,256};
        using(var logo=new Bitmap(@"assets\cosco.jpg"))
        using(var writer=new BinaryWriter(File.Create(@"assets\cosco.ico"))){
            writer.Write((short)0); writer.Write((short)1); writer.Write((short)sizes.Length);
            int offset=6+16*sizes.Length;
            foreach(int n in sizes){
                var data=Frame(logo,n);
                writer.Write((byte)n); writer.Write((byte)n); writer.Write((short)0);
                writer.Write((short)1); writer.Write((short)32);
                writer.Write(data.Length); writer.Write(offset);
                var cursor=writer.BaseStream.Position;
                writer.BaseStream.Position=offset;
                writer.Write(data); offset+=data.Length;
                writer.BaseStream.Position=cursor;
            }
        }
    }
}
