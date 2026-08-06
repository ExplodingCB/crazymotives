package com.crazymotives.mixin;

import com.crazymotives.config.CrazymotivesConfig;
import com.crazymotives.speed.TieredMinecart;
import com.crazymotives.block.HighSpeedRailBlock;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.entity.vehicle.minecart.MinecartBehavior;
import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Forces EVERY Crazymotives cart (any TieredMinecart: golden, wooden, diamond, netherite, ...) onto the new ("minecart improvements") movement
 * system even in worlds where that feature flag is off - which is the default
 * in 26.2.
 *
 * <p>The classic movement (OldMinecartBehavior) only corrects the cart height
 * on a slope when the cart crosses exactly one block in a tick. A golden
 * minecart does 2 blocks/tick (8 on a high-speed rail), skips that correction
 * and derails at the top of a slope - the "goes up a slope then shoots off the
 * other way" bug. NewMinecartBehavior walks the track rail by rail and is
 * correct at any speed.
 */
@Mixin(AbstractMinecart.class)
public abstract class AbstractMinecartMixin {

	@Shadow
	@Final
	@Mutable
	private MinecartBehavior behavior;

	@Inject(
			method = "<init>(Lnet/minecraft/world/entity/EntityType;Lnet/minecraft/world/level/Level;)V",
			at = @At("TAIL"))
	private void crazymotives$forceNewBehavior(EntityType<?> type, Level level, CallbackInfo ci) {
		// config.forceNewMovement=false leaves our carts on classic movement.
		// See ISSUES.md: classic movement derails above ~1 block/tick, so that
		// setting is an escape hatch for compatibility, not a supported mode.
		if (!CrazymotivesConfig.get().forceNewMovement) {
			return;
		}
		if ((Object) this instanceof TieredMinecart && !(this.behavior instanceof NewMinecartBehavior)) {
			this.behavior = new NewMinecartBehavior((AbstractMinecart) (Object) this);
		}
	}

	/**
	 * A powered rail pushes a resting cart in the direction of the redstone
	 * signal; the high-speed rail has to be recognised there as well.
	 */
	@Redirect(
			method = "getRedstoneDirection",
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/block/state/BlockState;is(Ljava/lang/Object;)Z"))
	private boolean crazymotives$pushOffHighSpeedRail(BlockState state, Object block) {
		return HighSpeedRailBlock.isPoweredRailLike(state, block);
	}
}
