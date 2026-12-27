#pragma once

#include "CoreMinimal.h"
#include "FlapRules.h"

/** Where the camera stands, and where that puts a place in the level on the screen. Plain sums, so the tests can check it without a picture. */
struct FStageView
{
	static constexpr float FieldOfView = 30.f;
	static constexpr float DistancePerWidth = 1.8660254f; // 0.5 / tan(15 degrees)

	FVector2D Centre = FVector2D(1000.f, 700.f);
	float Width = 3000.f;
	/** Degrees around the action and above it. Both are 0 in a flat level. */
	float Turn = 0.f, Tilt = 0.f;

	/** From the centre of the picture towards the camera. */
	FVector Arm() const
	{
		const float Around = FMath::DegreesToRadians(Turn), Above = FMath::DegreesToRadians(Tilt);
		return FVector(FMath::Sin(Around) * FMath::Cos(Above), FMath::Cos(Around) * FMath::Cos(Above), FMath::Sin(Above));
	}

	FRotator Facing(float Roll = 0.f) const { return FRotator(-Tilt, -90.f - Turn, Roll); }

	/** From 0 to 1 across and down a screen of this shape (height over width). Depth is towards the camera. */
	FVector2D OnScreen(const FVector2D& At, float Shape, float Depth = 0.f) const
	{
		const float Away = Width * FlapRules::StepBack(Shape) * DistancePerWidth;
		const FVector Ahead = -Arm(), Offset(At.X - Centre.X, Depth, At.Y - Centre.Y);
		const float Around = FMath::DegreesToRadians(Turn);
		const FVector Right(FMath::Cos(Around), -FMath::Sin(Around), 0.f), Up = Ahead ^ Right;
		const double Far = FMath::Max(Away + (Offset | Ahead), 1.0);
		const double Tall = Width * FlapRules::StepBack(Shape) * 9.0 / 16.0 * Far / Away;
		return FVector2D(0.5 + (Offset | Right) * Shape / Tall, 0.5 - (Offset | Up) / Tall);
	}

	/** True when all eight corners of a box are in the picture on a 16:9 screen, with this much room at the edges. */
	bool Shows(const FVector2D& At, const FVector2D& Half, float Deep = 0.f, float Room = 0.f) const
	{
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector2D Corner = OnScreen(At + FVector2D(i & 1 ? Half.X : -Half.X, i & 2 ? Half.Y : -Half.Y), 9.f / 16.f, i & 4 ? Deep : -Deep);
			if (FMath::Min(Corner.X, Corner.Y) < Room || FMath::Max(Corner.X, Corner.Y) > 1.f - Room)
			{
				return false;
			}
		}
		return true;
	}
};
