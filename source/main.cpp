// Written by KonPet

#include <citro2d.h>
#include <3ds.h>
#include <time.h>
#include <algorithm>

// original cat sheet: 102*42 -> 6 frames of 34*21 (3 wide x 2 high), 70ms
// rainbow: 6 sections of 8*2 px, 160ms
// lenny sheet: 200*73
// 3ds screen top resolution 400*240
// 3ds screen bottom resolution 320*240

// Animation state
static int cat_frame = 1;

// Colors in 32-bit RGBA color value
static constexpr u32 BEIGE = C2D_Color32(0xff, 0xcc, 0x99, 0xff);
static constexpr u32 PINK = C2D_Color32(0xff, 0x99, 0xff, 0xff);
static constexpr u32 FIUSHA = C2D_Color32(0xff, 0x33, 0x99, 0xff);
static constexpr u32 GREY = C2D_Color32(0x99, 0x99, 0x99, 0xff);
static constexpr u32 SALMON = C2D_Color32(0xff, 0x99, 0x99, 0xff);
static constexpr u32 WHITE = C2D_Color32(0xff, 0xff, 0xff, 0xff);
static constexpr u32 BG = C2D_Color32(0x0E, 0x4D, 0x8F, 0xFF);
static constexpr u32 RED = C2D_Color32(0xff, 0x00, 0x00, 0xff);
static constexpr u32 ORANGE = C2D_Color32(0xff, 0x99, 0x00, 0xff);
static constexpr u32 YELLOW = C2D_Color32(0xff, 0xff, 0x00, 0xff);
static constexpr u32 GREEN = C2D_Color32(0x33, 0xff, 0x00, 0xff);
static constexpr u32 BLUE = C2D_Color32(0x00, 0x99, 0xff, 0xff);
static constexpr u32 PURPLE = C2D_Color32(0x66, 0x33, 0xff, 0xff);

// Rainbow
static constexpr int RAINBOW_RECT_HEIGHT = 2;
static constexpr int RAINBOW_RECT_WIDTH = 8;
static constexpr int RAINBOW_SECTIONS = 6;
static constexpr int RAINBOW_FRAME_RATE_MS = 160;
// Cat
static constexpr int CAT_TILE_WIDTH = 34;
static constexpr int CAT_TILE_HEIGHT = 21;
static constexpr float CAT_SCALE = 4.0f;
static constexpr int CAT_POS_X = 150;
static constexpr int CAT_POS_Y = 80;
static constexpr int CAT_FRAME_RATE_MS = 70;
static constexpr int CAT_FRAMES = 6; // 3 x 2 grid

// Parallax offset limits (per-eye pixel shift, before scaling by the 3D slider)
static constexpr int OFFSET_MIN = -100;
static constexpr int OFFSET_MAX = 100;

// each rainbow section will move 8 pixes y example: 8, 16, 24, 32, 40, 48
static constexpr u32 RAINBOW_COLORS[] = {RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE};

// Cat tile struct
struct CatTile
{
	int x;
	int y;
};

// Cat tiles array (3 width x 2 height = 6 tiles)
static constexpr CatTile CAT_TILES[] = {
	// Row 1
	{0, 0},					 // Top-left
	{CAT_TILE_WIDTH, 0},	 // Top-middle
	{CAT_TILE_WIDTH * 2, 0}, // Top-right
	// Row 2
	{0, CAT_TILE_HEIGHT},				  // Bottom-left
	{CAT_TILE_WIDTH, CAT_TILE_HEIGHT},	  // Bottom-middle
	{CAT_TILE_WIDTH * 2, CAT_TILE_HEIGHT} // Bottom-right
};

void DrawRainbowSection(int x, int y)
{
	const int count = sizeof(RAINBOW_COLORS) / sizeof(RAINBOW_COLORS[0]);
	for (int i = 0; i < count; ++i)
	{
		C2D_DrawRectSolid(
			x,
			y + ((RAINBOW_RECT_HEIGHT * CAT_SCALE) * i),
			0,
			RAINBOW_RECT_WIDTH * CAT_SCALE,
			RAINBOW_RECT_HEIGHT * CAT_SCALE,
			RAINBOW_COLORS[i]);
	}
}

void DrawRainbow(int x, int y, int sections, bool inverted, bool alternative)
{
    for (int i = 0; i < sections; ++i){
        const bool odd = (i % 2) != 0;
        const bool offsetDown = alternative ? !odd : odd;
        DrawRainbowSection(
            // if inverted substract instead of adding to the x position
            x + ((RAINBOW_RECT_WIDTH * CAT_SCALE) * i) * (inverted ? -1 : 1),
            y + ((RAINBOW_RECT_HEIGHT * 2) * CAT_SCALE) + (offsetDown ? ((RAINBOW_RECT_HEIGHT /2)* CAT_SCALE) : 0));
    }
}

static inline bool DrawImageSectionAt(
	C2D_Image img,
	float x,
	float y,
	float depth,
	float srcX,
	float srcY,
	float srcW,
	float srcH,
	const C2D_ImageTint *tint = nullptr,
	float scaleX = 1.0f,
	float scaleY = 1.0f)
{
	const Tex3DS_SubTexture *base = img.subtex;
	const float uSpan = base->right - base->left;
	const float vSpan = base->bottom - base->top;

	const float u0 = base->left + uSpan * (srcX / base->width);
	const float v0 = base->top + vSpan * (srcY / base->height);
	const float u1 = base->left + uSpan * ((srcX + srcW) / base->width);
	const float v1 = base->top + vSpan * ((srcY + srcH) / base->height);

	Tex3DS_SubTexture subtex = *base;
	subtex.width = (u16)srcW;
	subtex.height = (u16)srcH;
	subtex.left = u0;
	subtex.top = v0;
	subtex.right = u1;
	subtex.bottom = v1;

	C2D_Image subimg = img;
	subimg.subtex = &subtex;

	return C2D_DrawImageAt(subimg, x, y, depth, tint, scaleX, scaleY);
}

// Draws the full scene to one eye target. Both eyes call this with mirrored
// parallax so every element fuses correctly in stereoscopic 3D.
static void RenderScene(C3D_RenderTarget *target,
						C2D_Image lenny, C2D_Image nyan,
						float upperX, float lowerX,
						float secondMove, int catFrame, bool rainbowAlt)
{
	C2D_TargetClear(target, BG);
	C2D_SceneBegin(target);

	// Lenny face - depth driven by upperX
	C2D_DrawImageAt(lenny, 100.0f + upperX, 30, 0);

	// Nyan cat + rainbow trail - depth driven by lowerX
	DrawRainbow((int)(CAT_POS_X + lowerX), CAT_POS_Y, RAINBOW_SECTIONS, true, rainbowAlt);
	DrawImageSectionAt(nyan,
					   CAT_POS_X + lowerX, CAT_POS_Y, 0,
					   CAT_TILES[catFrame].x, CAT_TILES[catFrame].y,
					   CAT_TILE_WIDTH, CAT_TILE_HEIGHT,
					   nullptr, CAT_SCALE, CAT_SCALE);

	// Animated cropped copy - depth driven by lowerX + secondMove
	DrawImageSectionAt(lenny, 100.0f + secondMove + lowerX, 140, 0, 0, 32, 32, 32);
}

int main()
{
	// Targets for left and right eye respectively
	C3D_RenderTarget *left;
	C3D_RenderTarget *right;

	C2D_SpriteSheet sheet;
	C2D_Image face;

	int keysD;
	int keysH;
	float slider;

	// Second image animation
	float secondMove = 0.0f;
	float secondDir = 1.0f;
	const float secondSpeed = 20.0f; // px/sec
	const float secondRange = 40.0f; // px
	u64 lastTimeMs = osGetTime();
	u64 lastCatFrameTimeMs = osGetTime();
	u64 lastRainbowFrameTimeMs = osGetTime();
	bool rainbowAlternative = true;

	// Per-eye offsets
	int offsetUpper = 0;
	int offsetLower = 0;

	// Initialize libraries
	romfsInit();
	gfxInitDefault();
	gfxSet3D(true); // Activate stereoscopic 3D
	C3D_Init(C3D_DEFAULT_CMDBUF_SIZE);
	C2D_Init(C2D_DEFAULT_MAX_OBJECTS);
	C2D_Prepare();
	consoleInit(GFX_BOTTOM, NULL);

	printf("\x1b[1;1H Stereoscopic 3D with citro2d\n");

	// Create targets for both eyes on the top screen
	left = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
	right = C2D_CreateScreenTarget(GFX_TOP, GFX_RIGHT);

	// Load images
	sheet = C2D_SpriteSheetLoad("romfs:/gfx/lenny.t3x");

	// Original Cat
	C2D_SpriteSheet original_sheet;
	C2D_Image original_face;
	original_sheet = C2D_SpriteSheetLoad("romfs:/gfx/original.t3x");

	const bool assetsOk = (sheet != nullptr) && (original_sheet != nullptr);
	if (assetsOk)
	{
		face = C2D_SpriteSheetGetImage(sheet, 0);
		original_face = C2D_SpriteSheetGetImage(original_sheet, 0);
	}
	else
	{
		printf("\x1b[5;1H Failed to load gfx assets. Press START.\n");
	}

	while (aptMainLoop())
	{
		// Handle user input
		hidScanInput();
		keysD = hidKeysDown();
		keysH = hidKeysHeld();

		if (keysD & KEY_START)
			break;

		if (!assetsOk)
			continue;

		if (keysD & KEY_DRIGHT || keysH & KEY_DUP)
			offsetUpper = std::min(offsetUpper + 1, OFFSET_MAX);
		if (keysD & KEY_DLEFT || keysH & KEY_DDOWN)
			offsetUpper = std::max(offsetUpper - 1, OFFSET_MIN);

		if (keysD & KEY_A || keysH & KEY_X)
			offsetLower = std::min(offsetLower + 1, OFFSET_MAX);
		if (keysD & KEY_Y || keysH & KEY_B)
			offsetLower = std::max(offsetLower - 1, OFFSET_MIN);

		slider = osGet3DSliderState();

		// Update second image animation
		u64 nowMs = osGetTime();
		float dt = (nowMs - lastTimeMs) / 1000.0f;
		lastTimeMs = nowMs;
		secondMove += secondDir * secondSpeed * dt;
		if (secondMove > secondRange)
		{
			secondMove = secondRange;
			secondDir = -1.0f;
		}
		else if (secondMove < -secondRange)
		{
			secondMove = -secondRange;
			secondDir = 1.0f;
		}

		if (nowMs - lastCatFrameTimeMs >= CAT_FRAME_RATE_MS)
		{
			cat_frame = (cat_frame + CAT_FRAMES - 1) % CAT_FRAMES;
			lastCatFrameTimeMs = nowMs;
		}

		if (nowMs - lastRainbowFrameTimeMs >= RAINBOW_FRAME_RATE_MS)
		{
			rainbowAlternative = !rainbowAlternative;
			lastRainbowFrameTimeMs = nowMs;
		}


		// Print useful information
		printf("\x1b[3;1H %.2f | %i | %i          \n", slider, offsetUpper, offsetLower);

		// Render the scene to both eyes with mirrored parallax
		C3D_FrameBegin(C3D_FRAME_SYNCDRAW);
		RenderScene(left, face, original_face,
					offsetUpper * slider, offsetLower * slider,
					secondMove, cat_frame, rainbowAlternative);
		RenderScene(right, face, original_face,
					-offsetUpper * slider, -offsetLower * slider,
					secondMove, cat_frame, rainbowAlternative);
		C3D_FrameEnd(0);
	}

	// Free spritesheet
	if (sheet)
		C2D_SpriteSheetFree(sheet);
	if (original_sheet)
		C2D_SpriteSheetFree(original_sheet);

	// De-initialize libraries
	C2D_Fini();
	C3D_Fini();
	gfxExit();
	romfsExit();
}
