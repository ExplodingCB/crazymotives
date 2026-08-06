package com.crazymotives;

import com.crazymotives.block.HighSpeedRailBlock;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.Minecart;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * A golden minecart that moves 5x faster than a regular minecart - and 20x
 * faster while it runs on a high-speed rail.
 *
 * <p>Minecraft 26.2 delegates minecart speed to a {@code MinecartBehavior},
 * and the entity's {@link #getMaxSpeed(ServerLevel)} method is the single
 * place where both the classic and the new "minecart improvements" behaviors
 * read the maximum speed from.
 *
 * <p>The golden minecart is always put on the new movement system (see
 * {@code AbstractMinecartMixin}); the classic one cannot handle more than one
 * block of movement per tick and derails on slopes.
 */
public class GoldenMinecart extends Minecart {

	/** 5x the speed of a normal minecart. */
	public static final double SPEED_MULTIPLIER = 5.0;

	public GoldenMinecart(EntityType<?> type, Level level) {
		super(type, level);
	}

	@Override
	protected double getMaxSpeed(ServerLevel level) {
		double base = super.getMaxSpeed(level);
		// On a high-speed rail the rail wins: 20x the *normal* base speed
		// (the two multipliers do not stack).
		return HighSpeedRailBlock.isOnHighSpeedRail(this, this.level())
				? base * HighSpeedRailBlock.SPEED_MULTIPLIER
				: base * SPEED_MULTIPLIER;
	}

	@Override
	protected Item getDropItem() {
		return ModItems.GOLDEN_MINECART;
	}

	@Override
	public ItemStack getPickResult() {
		return new ItemStack(ModItems.GOLDEN_MINECART);
	}
}
